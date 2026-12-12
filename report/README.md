# Báo cáo nộp bài

## Người nộp

- Họ tên và MSSV (hoặc tên nhóm): Dương Thị Huệ — 2A202603430
- Lớp (L3A / L3B): L3A
- Domain đã chọn: Voice Agent hỏi đáp tiếng Việt

## Video demo

Dài 1–2 phút, có đủ: một câu trả lời đúng, một câu ngoài phạm vi bị từ chối, một lần ngắt lời bot.
Đặt quyền *Bất kỳ ai có đường liên kết đều xem được*.

Link video: Chưa tải lên Google Drive. Cần quay và tải video theo ba tình huống bắt buộc;
repo chưa thể xác nhận quyền xem trước khi người nộp cung cấp link.

Trạng thái live: đã chuyển sang Ollama (`qwen2.5-7b-16k:latest`), Whisper `base`
và Piper `vi_VN-vais1000-medium`. `voice-agent check --online` xác nhận Ollama
kết nối được và các thư viện local đã cài; WebRTC client kết nối, Piper phát lời chào,
và Whisper đã xử lý audio trong phiên thử. Chưa công bố điểm nhận dạng hoặc latency
end-to-end vì chưa có phép đo kiểm soát và xác nhận chính xác transcript.

## Khai báo sử dụng AI

| Công cụ | Dùng cho phần nào |
| --- | --- |
| GitHub Copilot / Copilot SDK trong VS Code | Hỗ trợ viết và hoàn thiện knowledge base, bộ eval, tài liệu kiến trúc, tài liệu đánh giá và kiểm tra dự án |
| Claude Code (Anthropic) | Phân tích transcript live; viết `AutoRetrieve`, `CJKFilter` và script benchmark `scripts/bench_pipeline.py` kèm test; cập nhật `ARCHITECTURE.md`, `docs/EVALUATION.md` từ số liệu do script đo trên máy |

Không dùng AI thì ghi "Không sử dụng".
