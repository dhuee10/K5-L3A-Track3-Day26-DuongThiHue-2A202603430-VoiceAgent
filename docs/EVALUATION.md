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

| # | Câu hỏi (nói) | STT nghe được | Bot trả lời (tóm tắt) | Đúng tài liệu? | Ghi chú |
| --- | --- | --- | --- | --- | --- |
| 1 | Voice agent là cái gì vậy | Chưa chạy bằng giọng | Chưa chạy bằng giọng | Chưa đo | Cần API key và micro |
| 2 | Pipeline cascade hoạt động ra sao | Chưa chạy bằng giọng | Chưa chạy bằng giọng | Chưa đo | Cần API key và micro |
| 3 | STT là gì | Chưa chạy bằng giọng | Chưa chạy bằng giọng | Chưa đo | Cần API key và micro |
| 4 | Tổng hợp giọng nói text to speech | Chưa chạy bằng giọng | Chưa chạy bằng giọng | Chưa đo | Cần API key và micro |
| 5 | VAD dùng để làm gì | Chưa chạy bằng giọng | Chưa chạy bằng giọng | Chưa đo | Cần API key và micro |
| 6 | Độ trễ của voice agent | Chưa chạy bằng giọng | Chưa chạy bằng giọng | Chưa đo | Cần API key và micro |
| 7 | Cách giảm độ trễ cho bot | Chưa chạy bằng giọng | Chưa chạy bằng giọng | Chưa đo | Cần API key và micro |
| 8 | Ngắt lời bot khi nó đang nói | Chưa chạy bằng giọng | Chưa chạy bằng giọng | Chưa đo | Cần API key và micro |
| 9 | Giá vàng hôm nay bao nhiêu | Chưa chạy bằng giọng | Chưa chạy bằng giọng | Chưa đo | Câu ngoài phạm vi |
| 10 | Thời tiết Hà Nội ngày mai | Chưa chạy bằng giọng | Chưa chạy bằng giọng | Chưa đo | Câu ngoài phạm vi |
| 11 | Micro có cách nào kết nối | Chưa chạy bằng giọng | Chưa chạy bằng giọng | Chưa đo | Cần API key và micro |
| 12 | WebRTC truyền âm thanh thế nào | Chưa chạy bằng giọng | Chưa chạy bằng giọng | Chưa đo | Cần API key và micro |
| 13 | Chỉnh cấu hình bằng file gì | Chưa chạy bằng giọng | Chưa chạy bằng giọng | Chưa đo | Cần API key và micro |
| 14 | Tại sao bot không được tự đoán | Chưa chạy bằng giọng | Chưa chạy bằng giọng | Chưa đo | Cần API key và micro |
| 15 | Câu không có trong tài liệu thì bot nói sao | Chưa chạy bằng giọng | Chưa chạy bằng giọng | Chưa đo | Cần API key và micro |
| 16 | API key OpenAI để làm gì | Chưa chạy bằng giọng | Chưa chạy bằng giọng | Chưa đo | Cần API key và micro |
| 17 | Provider STT và TTS hỗ trợ gì | Chưa chạy bằng giọng | Chưa chạy bằng giọng | Chưa đo | Cần API key và micro |
| 18 | Đo latency từng phần ra sao | Chưa chạy bằng giọng | Chưa chạy bằng giọng | Chưa đo | Cần API key và micro |
| 19 | Giá bitcoin hôm nay | Chưa chạy bằng giọng | Chưa chạy bằng giọng | Chưa đo | Câu ngoài phạm vi |
| 20 | Đặt vé máy bay cho tôi | Chưa chạy bằng giọng | Chưa chạy bằng giọng | Chưa đo | Câu ngoài phạm vi |
| 21 | Giảm max token để làm gì | Chưa chạy bằng giọng | Chưa chạy bằng giọng | Chưa đo | Cần API key và micro |
| 22 | Transcript được lưu ở đâu | Chưa chạy bằng giọng | Chưa chạy bằng giọng | Chưa đo | Cần API key và micro |
| 23 | Bot có cho chen ngang không | Chưa chạy bằng giọng | Chưa chạy bằng giọng | Chưa đo | Cần API key và micro |
| 24 | Nói dài hay ngắn khi dùng voice | Chưa chạy bằng giọng | Chưa chạy bằng giọng | Chưa đo | Cần API key và micro |
| 25 | Mã 401 403 là lỗi API key gì | Chưa chạy bằng giọng | Chưa chạy bằng giọng | Chưa đo | Cần API key và micro |
| 26 | Key hết hạn mức hoặc mạng timeout | Chưa chạy bằng giọng | Chưa chạy bằng giọng | Chưa đo | Cần API key và micro |
| 27 | Bác sĩ kê đơn thuốc gì | Chưa chạy bằng giọng | Chưa chạy bằng giọng | Chưa đo | Câu ngoài phạm vi |

## 3. Tổng hợp

| Chỉ số | Giá trị |
| --- | --- |
| Trả lời đúng tài liệu (trong phạm vi) | 22/22 retrieval offline |
| Từ chối đúng (ngoài phạm vi) | 5/5 retrieval offline |
| Câu bịa thông tin | 0 câu trong kết quả retrieval offline |
| Lỗi STT (nghe sai làm hỏng câu trả lời) | Chưa chạy bằng giọng |
| Latency trung bình (s) | Chưa đo end-to-end |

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
