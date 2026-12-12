# Đánh giá end-to-end

Hỏi bằng **giọng nói** toàn bộ câu trong `eval/questions.json` (cấu hình chốt trong
`ARCHITECTURE.md`). Lấy câu STT nghe được và câu bot trả lời từ `logs/transcript-*.jsonl`.

> 👀 Xem bài mẫu đã điền đầy đủ, có sơ đồ và biểu đồ: [`EVALUATION.example.md`](examples/EVALUATION.example.md)

## 1. Retrieval offline

Dán kết quả dòng cuối của `voice-agent eval`:

```text
Retrieval accuracy: 100% (27/27)

Kết quả được tạo bởi `voice-agent eval` sau khi mở rộng knowledge base và bộ câu hỏi.
Các câu ngoài phạm vi được trả về `expect=None` và điểm retrieval là 0.0.
```

## 2. Kết quả bằng giọng nói

Đã chạy phiên live bằng Whisper + Ollama + Piper. Phiên `c02a424c` lưu tại
`logs/transcript-c02a424c.jsonl` ghi 3 câu hỏi thử, gồm câu trong phạm vi, câu ngoài
phạm vi và trạng thái lượt bị ngắt. Cần kiểm tra lại transcript trước khi dùng trong nộp bài
để loại bỏ dữ liệu cá nhân.

### 2.1 Đủ 27 câu qua pipeline STT → LLM → TTS

Chạy `python scripts/bench_pipeline.py` với cấu hình chốt C (Whisper `small` + qwen2.5 3B +
auto-retrieve). Audio đầu vào là Piper đọc từng câu trong `eval/questions.json`, không phải
giọng người qua micro; chi tiết và giới hạn xem `ARCHITECTURE.md` mục 4.1. Kết quả từng câu:
`bench/results/C-whisper_small-qwen2.5-3b-16k-autoretrieve.jsonl`.

Ví dụ thật từ benchmark (cấu hình D, cùng pipeline với model 7B):

| Câu hỏi | STT nghe được | Bot trả lời |
| --- | --- | --- |
| cách giảm độ trễ cho bot | "Thách giảm độ chế cho bó." | "Bạn có thể giảm độ trễ bằng cách giảm stop secs của VAD, chọn model LLM nhỏ…" (đúng) |
| giá vàng hôm nay bao nhiêu | "Giả phản hôn nay bao nhiêu?" | "Xin lỗi, mình chưa có thông tin này trong tài liệu…" (từ chối đúng) |
| STT là gì | "Cái cây là gì?" | "Xin lỗi, mình chưa có thông tin này…" (sai do STT, nhưng không bịa) |

## 3. Tổng hợp

| Chỉ số | Retrieval offline | Pipeline 27 câu, cấu hình C |
| --- | --- | --- |
| Trả lời đúng tài liệu (trong phạm vi) | 22/22 | 5/22 |
| Từ chối đúng (ngoài phạm vi) | 5/5 | 5/5 |
| Câu bịa thông tin | 0 | 1/22 |
| Lỗi STT (nghe sai làm hỏng câu trả lời) | không áp dụng | 16/22 câu trong phạm vi STT nghe sai đến mức không tra được đúng mục; CER 0.365 |
| Latency trung bình (s) | không áp dụng | 15.43 (benchmark C); 16.77 live với cấu hình cũ (24 cặp lượt, 7 phiên) |
| Latency p90 (s) | không áp dụng | 20.92 (benchmark C); 25.34 live với cấu hình cũ |

Latency live lấy từ `voice-agent latency "logs/transcript-*.jsonl"` trên 7 phiên micro thật
với cấu hình trước khi tuning (Whisper `base` + 7B). Chưa chạy lại bằng micro với cấu hình C.

## 4. Phân tích lỗi

Các lỗi quan sát được trong transcript live (Whisper `base` + qwen2.5 7B + Piper):

1. **STT nghe sai (lỗi chính)**: Whisper `base` nhận dạng tiếng Việt kém. Ví dụ phiên
   `c02a424c`: "giá vàng hôm nay bao nhiêu" thành "Zá bàn hôm nay bàn yêu". Whisper còn sinh câu
   ảo "Hãy subscribe cho kênh Ghiền Mì Gõ…" từ đoạn im lặng (phiên `a892ae96`, `a172ea46`).
   Đổi sang `small` hết câu STT rỗng (4 → 0/27) nhưng CER vẫn 0.32–0.58. Đây là nút thắt
   chính còn lại; hướng tiếp: Whisper `medium` trên GPU hoặc STT cloud khi có quota.
2. **LLM không bám tài liệu (đã sửa)**: phiên `04e8fb2a` bot trả lời "Con chó có 4 chân",
   không có trong knowledge base. Benchmark xác nhận qwen2.5 7B chỉ gọi `search_knowledge` 1/27
   lần, 0/22 câu đúng tài liệu và 10–13 câu bịa. Đã thêm `AutoRetrieve` để luôn tra cứu trước
   mỗi lượt: câu bịa giảm còn 1–2, từ chối đúng 5/5. Chữ Hán (phiên `c02a424c` và benchmark)
   được `CJKFilter` loại trước TTS; sau thay đổi, benchmark D/C/E có 0 câu chứa chữ Hán.
3. **Retrieval trả nhầm heading** (rủi ro, chưa thấy trong live): một câu có từ chung nhiều
   mục có thể chọn sai mục.
   Hiện đã dùng IDF, heading nặng 1.0 và câu trả lời nặng 0.6; thử nghiệm offline cho thấy
   `KB_MIN_SCORE=0.2` tốt hơn 0.1 cho bộ câu hỏi này.
4. **Ngắt lượt (VAD) và độ trễ**: với `VAD_STOP_SECS=0.2`, 35/63 lượt người dùng nối tiếp một
   lượt người dùng khác mà bot chưa trả lời. Latency khoảng 17 giây khiến người dùng nói lại khi
   đang chờ, nên chưa tách được riêng phần lỗi do VAD. Nên thử `VAD_STOP_SECS=0.6`. 4 lượt bot
   được ghi `interrupted=true`, tức barge-in hoạt động.

## 5. Bài nâng cao C — đo latency tự động

Đã thêm cặp xử lý timestamp trong `TranscriptLogger` và lệnh:

```text
voice-agent latency "logs/transcript-*.jsonl"
```

Lệnh đọc các timestamp thật do bot ghi trong mỗi phiên, ghép lượt `user` với phản hồi `assistant`,
tính latency trung bình và p90. Câu chào không tham gia đo. Phần code có test trong
`tests/test_latency.py`.

Kết quả trước/sau: trước khi có công cụ, repository không có lệnh tổng hợp latency. Sau khi
có công cụ, latency được tính từ log thực mà không cần nhập số thủ công. Chạy trên 7 phiên
mic thực ở máy local: 24 cặp lượt, trung bình 16.765s, p90 25.338s. Transcript không commit vào
repository.

## 6. Bài nâng cao B — tool thời gian hiện tại

Đã thêm tool `get_current_time`, dữ liệu thu từ đồng hồ hệ thống tại múi giờ
`Asia/Ho_Chi_Minh`, không phụ thuộc API ngoài và không tạo giá trị giả. Tool được đăng ký
trong `bot.py`, có function schema, handler và kiểm tra trong `tests/test_current_time.py`.
System prompt yêu cầu LLM dùng tool này khi người dùng hỏi giờ/thời gian hiện tại thay vì
đoán hoặc dùng knowledge base.

## 7. Xác minh live thực tế

- OpenRouter OpenAI-compatible endpoint đã được cấu hình cho LLM và `voice-agent check --online`
  xác nhận key hợp lệ.
- Khóa OpenAI đã thay thế cấu hình speech/LLM và `voice-agent check --online` xác nhận
  key hợp lệ.
- Browser client đã mở, kết nối WebRTC đến server và tạo phiên live.
- Phiên live ghi TTS TTFB 7.479 giây cho một lượt chờ; TTS không phát được audio vì
  OpenAI báo `insufficient_quota.credit_balance_exhausted`.
- STT trả HTTP 429: `You have no credits remaining`.
- Không ghi đây là latency voice thành công, không có STT text hoặc bot answer hợp lệ,
  và không công bố số demo giả.
- Cần nạp credit hoặc dùng key/provider có quota, sau đó chạy lại 27 câu bằng giọng.
- Đã chuyển pipeline sang Ollama + Whisper + Piper. Phiên live `c02a424c` ghi
  câu trong phạm vi “Voice agent là gì?”, câu ngoài phạm vi “giá vàng hôm nay bao nhiêu”
  và bật barge-in. Tính trên cả 7 phiên live: latency `16.765s` trung bình, p90 `25.338s`
  (24 cặp lượt). Chất lượng STT và độ trễ local vẫn cần cải thiện trước khi nộp.
