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

## 3. Tổng hợp

| Chỉ số | Giá trị |
| --- | --- |
| Trả lời đúng tài liệu (trong phạm vi) | 22/22 retrieval offline |
| Từ chối đúng (ngoài phạm vi) | 5/5 retrieval offline |
| Câu bịa thông tin | 0 câu trong kết quả retrieval offline |
| Lỗi STT (nghe sai làm hỏng câu trả lời) | Chưa chạy bằng giọng |
| Latency trung bình (s) | 15.334 giây trong 2 cặp lượt đã ghép |
| Latency p90 (s) | 22.647 giây trong 2 cặp lượt đã ghép |

## 4. Phân tích lỗi

Ba nhóm rủi ro chưa xác nhận bằng giọng là:

1. **STT nghe sai**: biến thể phát âm hoặc thiếu dấu có thể làm query retrieval kém chính xác.
   Cách giảm là chuẩn hoá tiếng Việt trong engine tìm kiếm và thử lại câu ngắn nếu kết quả mơ hồ.
2. **Retrieval trả nhầm heading**: một câu có từ chung nhiều mục có thể chọn sai mục.
   Hiện đã dùng IDF, heading nặng 1.0 và câu trả lời nặng 0.6; thử nghiệm offline cho thấy
   `KB_MIN_SCORE=0.2` tốt hơn 0.1 cho bộ câu hỏi này.
3. **Ngắt lời và TTS**: stop secs quá nhỏ có thể cắt câu, còn giọng hoặc tốc độ không phù hợp
   có thể làm người dùng nghe khó. Cần kiểm tra bằng micro và tai nghe với cấu hình
   `VAD_STOP_SECS=0.6` nếu câu nói bị cắt.

## 5. Bài nâng cao C — đo latency tự động

Đã thêm cặp xử lý timestamp trong `TranscriptLogger` và lệnh:

```text
voice-agent latency "logs/transcript-*.jsonl"
```

Lệnh đọc các timestamp thật do bot ghi trong mỗi phiên, ghép lượt `user` với phản hồi `assistant`,
tính latency trung bình và p90. Câu chào không tham gia đo. Phần code có test trong
`tests/test_latency.py`.

Kết quả trước/sau: trước khi có công cụ, repository không có lệnh tổng hợp latency. Sau khi
có công cụ, latency có thể được tính từ log thực mà không cần nhập số thủ công. Chưa có
transcript phiên mic thực trong repository nên không công bố số latency giả.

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
  và bật barge-in. Transcript thực cho phép tính latency `15.334s` trung bình,
  p90 `22.647s`; chất lượng micro và độ trễ local vẫn cần cải thiện trước nộp.
