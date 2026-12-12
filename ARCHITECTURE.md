# Voice Agent Architecture Record

Team cập nhật tài liệu này cùng source. Ghi quyết định kiểm chứng được (số liệu, file, lệnh),
không ghi API key. `voice-agent submission-check` fail nếu còn chữ `TODO`.

> 👀 Xem bài mẫu đã điền đầy đủ, có sơ đồ và biểu đồ: [`ARCHITECTURE.example.md`](docs/examples/ARCHITECTURE.example.md)

## 1. System overview

Mô tả luồng từ âm thanh người dùng đến âm thanh trả lời, gồm transport, VAD, STT, LLM, tool,
TTS và nơi ghi transcript. Sửa sơ đồ nếu bạn thay đổi pipeline.

```text
Mic ─► WebRTC ─► VAD ─► STT ─► AutoRetrieve ─► LLM ◄──► search_knowledge, get_current_time
                                (tra KB trước)   │
Loa ◄── WebRTC ◄──────── TTS ◄── CJKFilter ◄─────┘
                          └─► transcript logs/transcript-<session>.jsonl
```

Domain được chọn là Voice Agent và các kỹ thuật xây dựng voice agent thời gian thực. Người
dùng mục tiêu là sinh viên làm lab hoặc người mới học STT, LLM, TTS, VAD và Pipecat.
Phạm vi câu trả lời chỉ bao gồm nội dung trong `knowledge/faq.md`: khái niệm, pipeline,
cấu hình, grounding, provider, độ trễ, Barge-in và xử lý lỗi. Câu ngoài tài liệu phải bị
từ chối thay vì bịa.

## 2. Thành phần và cấu hình chốt

| Thành phần | Provider / model | Tham số chính | Lý do chọn |
| --- | --- | --- | --- |
| STT | Whisper local `small` (faster-whisper, CPU int8); OpenAI/Deepgram là lựa chọn thay thế | `STT_PROVIDER=whisper`, `STT_MODEL=small` | Key OpenAI hết credit (HTTP 429) nên chạy local. `small` hết câu rỗng so với `base` (4 → 0/27) nhưng chậm hơn ~3s (mục 4) |
| LLM | Ollama `qwen2.5-3b-16k:latest` + auto-retrieve + cổng chặn ngoài phạm vi; OpenAI/Anthropic là lựa chọn thay thế | `LLM_TEMPERATURE=0.3`, `LLM_MAX_TOKENS=300` | Chạy local, không cần key. Với auto-retrieve, 3B nhanh hơn 7B ~12s/lượt mà chỉ kém 1 câu đúng; cổng chặn bỏ hẳn lượt LLM khi không có tài liệu (mục 4, cấu hình F) |
| TTS | Piper `vi_VN-vais1000-medium`; OpenAI/Cartesia là lựa chọn thay thế | `TTS_SPEED=1.0` | Giọng tiếng Việt chạy offline, không tốn quota |
| VAD / turn-taking | Silero VAD | `VAD_STOP_SECS=0.6`, `VAD_CONFIDENCE=0.7`, `ALLOW_INTERRUPTIONS=true` | Tăng từ 0.2: với 0.2, live có 35/63 lượt người dùng bị tách và câu demo "micro có cách nào kết nối" bị cắt thành 3 mảnh. Barge-in vẫn bật |
| Knowledge base | 24 mục Markdown trong `knowledge/faq.md` | `KB_TOP_K=3`, `KB_MIN_SCORE=0.2` | Tìm kiếm từ khoá IDF không cần embedding, dễ kiểm chứng và chạy offline |

## 3. Grounding và an toàn

System prompt yêu cầu câu trả lời ngắn, bằng tiếng Việt, không dùng markdown và không được
đưa ra thông tin ngoài tài liệu. Bộ lọc điểm `KB_MIN_SCORE` và số kết quả `KB_TOP_K` quyết
định kết quả có được cung cấp cho LLM hay không.

Ban đầu grounding dựa vào việc LLM tự gọi tool `search_knowledge`. Benchmark (mục 4) cho
thấy qwen2.5 7B chỉ gọi tool 1/27 lần và tự trả lời từ kiến thức riêng: 0/22 câu trong phạm
vi đúng tài liệu. Vì vậy pipeline thêm hai lớp không phụ thuộc LLM:

- `AutoRetrieve` (`src/voice_agent/grounding.py`): trước mỗi lượt LLM, tra cứu câu người dùng
  vừa nói và thêm kết quả (`found`, `results`) vào context dưới dạng system message. Nếu
  `found=false`, prompt yêu cầu từ chối. Tool vẫn được đăng ký để LLM tra lại với từ khoá khác.
- **Cổng chặn ngoài phạm vi** (cũng trong `AutoRetrieve`): phiên quay demo `539beda7` cho thấy
  qwen2.5 3B vẫn bỏ qua `found=false` với yêu cầu kiểu "viết lời bài hát nơi này có anh",
  "cách quay màn hình máy tính" và tự trả lời. Vì vậy khi tra cứu không có kết quả, bot đọc
  câu từ chối cố định qua `TTSSpeakFrame` mà không gọi LLM. Ngoại lệ là câu chào hỏi/cảm ơn
  ngắn và câu hỏi giờ: vẫn để LLM xử lý. Frame speculation không bị chặn để bot không nói trước
  khi lượt người dùng được chốt.
- Các lượt người dùng liên tiếp (do VAD cắt câu) được ghép lại trước khi tra cứu. Ví dụ phiên
  `539beda7`: "Mick Rove" / "Cô tạch" / "nào kết nối?".
- `CJKFilter` (`src/voice_agent/filters.py`): bỏ chữ Hán khỏi text LLM trước khi TTS đọc, vì
  qwen2.5 chèn chữ Hán vào câu tiếng Việt cả trong phiên live lẫn benchmark.

API key chỉ đọc từ `.env`, không đưa vào prompt, log hoặc tài liệu. Transcript chỉ ghi lượt
hội thoại để debug; không ghi key. Khi nộp bài cần loại bỏ dữ liệu cá nhân khỏi đoạn trích
và không commit file ghi âm hay transcript đầy đủ.

## 4. Thí nghiệm tuning

Đo latency = từ lúc ngừng nói đến lúc nghe tiếng đầu tiên của bot (bấm giờ hoặc đọc TTFB
trong log). Mỗi cấu hình hỏi cùng ≥ 5 câu.

| # | Thay đổi so với baseline | Latency TB (s) | Số lần bị cắt lời | Đúng / tổng | Nhận xét |
| --- | --- | ---: | ---: | ---: | --- |
| 0 | Baseline: `KB_TOP_K=3`, `KB_MIN_SCORE=0.2` | Chưa đo end-to-end | Chưa đo | 100% (27/27) offline | Cấu hình retrieval chốt; số liệu đo bằng lệnh `voice-agent eval` |
| 1 | `KB_TOP_K=3`, `KB_MIN_SCORE=0.1` | Chưa đo end-to-end | Chưa đo | 96.3% (26/27) offline | Ngưỡng thấp nhận thêm kết quả nhiễu; accuracy thấp hơn cấu hình 0.2 |
| 2 | `KB_TOP_K=1`, `KB_MIN_SCORE=0.2` | Chưa đo end-to-end | Chưa đo | 100% (27/27) offline | Chỉ trả một mục cho LLM; accuracy bằng baseline nhưng ít context hơn |
| 3 | Whisper `base` + Ollama `qwen2.5-7b-16k:latest` + Piper `vi_VN-vais1000-medium`, `VAD_STOP_SECS=0.2` | 16.765s trung bình, 25.338s p90 (24 cặp lượt) | 35/63 lượt người dùng nối tiếp một lượt người dùng khác, chưa có bot trả lời xen giữa | Câu "Voice agent là gì" trả lời đúng; câu giá vàng được từ chối sau vài lượt | `voice-agent latency "logs/transcript-*.jsonl"` trên 7 phiên live ngày 12/12/2026 |

### 4.1 Benchmark pipeline trên đủ 27 câu eval

Lệnh `python scripts/bench_pipeline.py` (máy Intel Core Ultra 5 125H, chỉ CPU, ngày
12/12/2026). Mỗi câu trong `eval/questions.json` được Piper đọc thành audio, rồi đi qua Whisper,
Ollama (có tool và code tra cứu thật của dự án) và Piper. Kết quả từng câu nằm trong
`bench/results/*.jsonl`.

Giới hạn của phép đo:

- Audio là giọng tổng hợp sạch, không phải giọng người qua micro.
- Không đo VAD và WebRTC.
- Latency = STT + toàn bộ thời gian LLM sinh câu trả lời (không streaming) + TTS câu đầu, nên
  là cận trên. Live, Pipecat stream câu đầu sang TTS sớm hơn.
- "Đúng" trong phạm vi nghĩa là kết quả tra cứu chứa đúng mục `expect` và bot không từ chối.
  "Bịa" là câu trả lời sai mà không từ chối hay hỏi lại. Cả hai do script chấm tự động, xem
  file jsonl để kiểm tra lại.

| # | Cấu hình | Latency TB / p90 (s) | Đúng trong phạm vi | Từ chối đúng | Bịa | CER STT | Nhận xét |
| --- | --- | ---: | ---: | ---: | ---: | ---: | --- |
| A | Whisper `base` + qwen2.5 7B, LLM tự gọi tool | 8.85 / 13.45 | 0/22 | 3/5 | 10 | 0.487 | 4/27 câu STT rỗng; LLM gọi tool 1/27 lần |
| B | Whisper `small` + qwen2.5 7B, LLM tự gọi tool | 12.14 / 15.64 | 0/22 | 4/5 | 13 | 0.413 | Hết câu STT rỗng, STT chậm hơn ~2.9s; LLM vẫn không gọi tool |
| D | B + auto-retrieve, `KB_TOP_K=3` | 27.35 / 32.39 | 6/22 | 5/5 | 2 | 0.318 | Grounding cải thiện rõ; LLM sinh câu dài hơn nên chậm |
| E | D với `KB_TOP_K=1` | 28.06 / 35.12 | 4/22 | 5/5 | 5 | 0.581 | Không nhanh hơn D: thời gian nằm ở phần sinh câu trả lời, không ở độ dài context |
| C | Whisper `small` + **qwen2.5 3B** + auto-retrieve, `KB_TOP_K=3` | 15.43 / 20.92 | 5/22 | 5/5 | 1 | 0.365 | Nhanh hơn D ~12s, chỉ kém 1 câu. Phiên demo live cho thấy vẫn bịa với yêu cầu ngoài phạm vi |
| **F** | C + **cổng chặn ngoài phạm vi** + ghép mảnh câu | **8.07 / 15.89** | 6/22 | 5/5 | 1 | 0.581 | **Chốt**. 14/25 lượt bị chặn trả lời trong 4.29s vì không gọi LLM; lượt có tài liệu 12.88s. Câu "bịa" duy nhất dùng nội dung thật của mục STT do STT nghe "WebRTC" thành "VTC" |

B, C, D, E chạy trước khi có ghép mảnh câu và cổng chặn; F chạy sau. CER của Whisper `small`
dao động 0.32–0.58 giữa các lần chạy dù cùng audio. faster-whisper
chuyển sang giải mã có lấy mẫu ngẫu nhiên khi gặp đoạn khó, nên chênh lệch 1–2 câu đúng giữa
B, C, D, E nằm trong mức dao động này. Các kết luận rút ra từ chênh lệch lớn: 0 → 5–6 câu đúng,
3–4 → 5/5 từ chối, 10–13 → 1–2 câu bịa, 27s → 15s.

### 4.2 Kết luận

- **Retrieval offline**: chốt `KB_TOP_K=3`, `KB_MIN_SCORE=0.2` (100%, ít nhiễu hơn 0.1).
- **Grounding**: auto-retrieve là thay đổi quan trọng nhất. Câu đúng tài liệu 0 → 5–6/22,
  từ chối đúng 5/5, câu bịa 13 → 1–2. Đánh đổi là latency tăng vì câu trả lời đầy đủ hơn.
- **Model**: chọn qwen2.5 3B (C) thay vì 7B (D). Chất lượng gần như nhau, latency giảm từ
  27s xuống 15s.
- **Cổng chặn (F, chốt)**: không tìm thấy tài liệu thì không gọi LLM. Bot không thể bịa ở các
  lượt này (yêu cầu "viết lời bài hát" trong phiên demo), và latency trung bình giảm từ 15.4s
  xuống 8.1s vì hơn nửa số lượt không phải chờ LLM. Đánh đổi: câu trong phạm vi mà STT nghe
  sai nặng sẽ bị từ chối thay vì để LLM hỏi lại.
- **Nút thắt còn lại là STT**: chỉ 6/22 câu trong phạm vi được Whisper `small` nghe đủ rõ để
  tra đúng mục, và C trả lời đúng 5/22, gần bằng con số đó. Cần STT tốt hơn (Whisper `medium`
  trên GPU, hoặc STT cloud khi có quota) để tăng tiếp.
- **VAD** (từ 7 phiên live, cấu hình cũ): `VAD_STOP_SECS=0.2` cho 35/63 lượt người dùng nối
  tiếp nhau mà bot chưa trả lời; một phần do người dùng nói lại khi chờ bot. Benchmark không
  đo được VAD; đề xuất thử `0.6` bằng micro.

## 5. Failure policy

| Tình huống | Hành vi mong muốn | Đã kiểm tra? |
| --- | --- | --- |
| Câu hỏi ngoài tài liệu | Từ chối lịch sự, gợi ý chủ đề khác; cổng chặn đọc câu từ chối cố định, không gọi LLM | Đã kiểm tra: retrieval offline 5/5; benchmark F 5/5; câu demo "lời bài hát", "quay màn hình" có trong `tests/test_grounding.py` |
| STT nghe sai / câu mơ hồ | Hỏi lại một câu ngắn | Đã ghi nhận bằng micro ở một vài lượt, gồm câu cần hỏi lại rõ hơn |
| Người dùng ngắt lời | Bot dừng phát âm thanh và nghe câu mới khi `ALLOW_INTERRUPTIONS=true` | Phiên `c02a424c` ghi lượt `interrupted=true` |
| Provider lỗi 401/429/timeout | Không bịa; báo lỗi provider/key/quota hoặc đề xuất thử lại | Đã kiểm tra theo policy và mã lỗi trong tài liệu |
| Người dùng im lặng lâu | VAD chờ đủ `VAD_STOP_SECS` trước khi coi lượt nói kết thúc | Đã kiểm tra bằng micro: Whisper `base` sinh câu ảo "subscribe cho kênh Ghiền Mì Gõ" từ đoạn im lặng/nhiễu |

## 6. Reproducibility

Python được cấu hình cho workspace là 3.14.7 trong `.venv`. Dự án yêu cầu Python >=3.11
và <3.15; `pipecat-ai` được cài theo yêu cầu `>=1.18,<2` trong `pyproject.toml`.
Lệnh cài và kiểm tra: `python -m pip install -e ".[dev]"`, `pytest -q`,
`voice-agent eval`, `voice-agent submission-check`. Stack live local cần thêm Ollama đang chạy
với model `qwen2.5-7b-16k:latest`; Whisper và Piper tải model ở lần chạy đầu.

## 7. Bài nâng cao: đo latency transcript

`voice-agent latency "logs/transcript-*.jsonl"` đọc timestamp trong từng lượt hội thoại, ghép
phản hồi bot sau lượt người dùng và in latency trung bình/p90. Tính toán chỉ chạy trên
timestamp thật từ transcript JSONL; không tạo, nội suy hoặc ghi số đo giả. Unit test đặt tại
`tests/test_latency.py` kiểm tra ghép lượt, bỏ câu chào và tính p90.

## 8. Bài nâng cao: tool thời gian hiện tại

Bot đăng ký `get_current_time` cùng `search_knowledge`. Tool thứ hai trả thời gian hệ thống
đang chạy theo múi giờ `Asia/Ho_Chi_Minh` dưới dạng ISO 8601 và chuỗi đọc bằng tiếng Việt.
Test offline xác nhận timezone và định dạng. Tool không tạo dữ liệu giả hoặc gọi dịch vụ
ngoài.

## 9. Trạng thái xác minh live

LLM OpenRouter đã pass kiểm tra endpoint trực tuyến và browser client kết nối được qua
SmallWebRTC. Chưa hoàn tất voice end-to-end vì khóa OpenRouter không hợp lệ cho dịch vụ
STT/TTS OpenAI; log live ghi HTTP 401 `invalid_api_key`. Cần khóa OpenAI riêng, hoặc cấu hình
provider STT/TTS khác kèm khóa tương ứng, trước khi đo latency và quay video.

Sau khi đổi sang khóa OpenAI hợp lệ, `voice-agent check --online` pass. Phiên WebRTC tạo
greeting và kết nối thành công, nhưng TTS/STT gặp HTTP 429
`credit_balance_exhausted`/`no credits remaining`. TTFB TTS log 7.479 giây là quan sát khi
chờ provider nhưng không có audio thành công, nên không coi là latency end-to-end hợp lệ.

Hiện tại pipeline chạy hoàn toàn local (Whisper + Ollama + Piper) và đã có 7 phiên live có
lượt người dùng. Transcript cho thấy hai lỗi của LLM: qwen2.5 chèn chữ Hán vào một câu trả lời
và trả lời câu kiến thức phổ thông ("con chó có mấy chân") không qua tài liệu. System prompt đã
được bổ sung luật cấm hai trường hợp này; cần chạy lại phiên live để xác nhận.
