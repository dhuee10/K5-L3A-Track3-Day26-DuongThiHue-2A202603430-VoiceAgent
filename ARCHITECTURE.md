# Voice Agent Architecture Record

Team cập nhật tài liệu này cùng source. Ghi quyết định kiểm chứng được (số liệu, file, lệnh),
không ghi API key. `voice-agent submission-check` fail nếu còn chữ `TODO`.

> 👀 Xem bài mẫu đã điền đầy đủ, có sơ đồ và biểu đồ: [`ARCHITECTURE.example.md`](docs/examples/ARCHITECTURE.example.md)

## 1. System overview

Mô tả luồng từ âm thanh người dùng đến âm thanh trả lời, gồm transport, VAD, STT, LLM, tool,
TTS và nơi ghi transcript. Sửa sơ đồ nếu bạn thay đổi pipeline.

```text
Mic ─► WebRTC ─► VAD ─► STT ─► LLM ◄──► search_knowledge
                                │
Loa ◄── WebRTC ◄──────── TTS ◄──┘
```

Domain được chọn là Voice Agent và các kỹ thuật xây dựng voice agent thời gian thực. Người
dùng mục tiêu là sinh viên làm lab hoặc người mới học STT, LLM, TTS, VAD và Pipecat.
Phạm vi câu trả lời chỉ bao gồm nội dung trong `knowledge/faq.md`: khái niệm, pipeline,
cấu hình, grounding, provider, độ trễ, Barge-in và xử lý lỗi. Câu ngoài tài liệu phải bị
từ chối thay vì bịa.

## 2. Thành phần và cấu hình chốt

| Thành phần | Provider / model | Tham số chính | Lý do chọn |
| --- | --- | --- | --- |
| STT | Whisper local `base` (faster-whisper, CPU int8); OpenAI/Deepgram là lựa chọn thay thế | `STT_PROVIDER=whisper`, `STT_MODEL=base` | Key OpenAI hết credit (HTTP 429) nên chuyển sang chạy local; `base` nhận dạng tiếng Việt kém, nên thử `small` |
| LLM | Ollama `qwen2.5-7b-16k:latest`; OpenAI/Anthropic là lựa chọn thay thế | `LLM_TEMPERATURE=0.3`, `LLM_MAX_TOKENS=300` | Chạy local, không cần key; hỗ trợ function calling cho `search_knowledge` |
| TTS | Piper `vi_VN-vais1000-medium`; OpenAI/Cartesia là lựa chọn thay thế | `TTS_SPEED=1.0` | Giọng tiếng Việt chạy offline, không tốn quota |
| VAD / turn-taking | Silero VAD | `VAD_STOP_SECS=0.2`, `VAD_CONFIDENCE=0.7`, `ALLOW_INTERRUPTIONS=true` | Cấu hình nhanh và cho phép barge-in; có thể tăng stop secs nếu bot cắt lời do người dùng ngập ngừng |
| Knowledge base | 24 mục Markdown trong `knowledge/faq.md` | `KB_TOP_K=3`, `KB_MIN_SCORE=0.2` | Tìm kiếm từ khoá IDF không cần embedding, dễ kiểm chứng và chạy offline |

## 3. Grounding và an toàn

System prompt yêu cầu câu trả lời ngắn, bằng tiếng Việt, không dùng markdown và không được
đưa ra thông tin ngoài tài liệu. Với mỗi câu người dùng, agent phải gọi tool
`search_knowledge`; tool được triển khai như một lớp tra cứu duy nhất trên knowledge base.
Nếu tool trả về `found=false` hoặc danh sách rỗng, agent phải nói chưa có thông tin trong
tài liệu và đề nghị chủ đề liên quan thay vì tự trả lời. Bộ lọc điểm `KB_MIN_SCORE` và số
kết quả `KB_TOP_K` quyết định kết quả có được cung cấp cho LLM hay không.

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

Kết luận cấu hình chốt cho kiểm tra offline là `KB_TOP_K=3` với
`KB_MIN_SCORE=0.2`: accuracy 100% và ít kết quả nhiễu hơn cấu hình 0.1.
Cấu hình live local (#3) chạy được end-to-end nhưng chậm, khoảng 17 giây mỗi lượt trên CPU.
`VAD_STOP_SECS=0.2` làm câu người dùng bị tách thành nhiều lượt: 35/63 lượt người dùng nối
tiếp nhau mà bot chưa trả lời. Một phần do người dùng nói lại trong lúc chờ bot, nên con số
này chưa tách được riêng lỗi VAD. Lần đo tiếp theo nên thử `VAD_STOP_SECS=0.6` và Whisper
`small` với cùng ≥ 5 câu.

## 5. Failure policy

| Tình huống | Hành vi mong muốn | Đã kiểm tra? |
| --- | --- | --- |
| Câu hỏi ngoài tài liệu | Từ chối lịch sự, gợi ý chủ đề khác | Đã kiểm tra offline bằng câu ngoài phạm vi |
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
