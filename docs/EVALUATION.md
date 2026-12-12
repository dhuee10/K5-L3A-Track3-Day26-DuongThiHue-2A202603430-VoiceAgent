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
| Lỗi STT (nghe sai làm hỏng câu trả lời) | Phổ biến với Whisper `base`; chưa chạy đủ 27 câu bằng giọng |
| Latency trung bình (s) | 16.765 giây trong 24 cặp lượt (7 phiên live) |
| Latency p90 (s) | 25.338 giây trong 24 cặp lượt (7 phiên live) |

Số latency lấy từ `voice-agent latency "logs/transcript-*.jsonl"`. Các chỉ số đúng/từ chối ở
trên vẫn là retrieval offline. Chưa có lượt chạy đủ 27 câu bằng giọng.

## 4. Phân tích lỗi

Các lỗi quan sát được trong transcript live (Whisper `base` + qwen2.5 7B + Piper):

1. **STT nghe sai (lỗi chính)**: Whisper `base` nhận dạng tiếng Việt kém. Ví dụ phiên
   `c02a424c`: "giá vàng hôm nay bao nhiêu" thành "Zá bàn hôm nay bàn yêu". Whisper còn sinh câu
   ảo "Hãy subscribe cho kênh Ghiền Mì Gõ…" từ đoạn im lặng (phiên `a892ae96`, `a172ea46`).
   Hướng sửa: đổi `STT_MODEL=small` hoặc lớn hơn, đổi lại STT cloud khi có quota, nói gần micro.
2. **LLM không bám tài liệu**: phiên `04e8fb2a` bot trả lời "Con chó có 4 chân" mà không có
   trong knowledge base. Một câu trả lời trong phiên `c02a424c` bị chèn chữ Hán. System prompt
   đã thêm luật cấm hai trường hợp này; cần xác nhận lại bằng giọng.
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
