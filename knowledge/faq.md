# Knowledge base mẫu — Voice Agent cơ bản

Mỗi mục bắt đầu bằng "## Câu hỏi". Phần bên dưới là câu trả lời mà agent được phép dùng.
Học viên thay file này bằng tài liệu của domain mình chọn (tối thiểu 15 mục).

## Voice agent là gì?
Voice agent là hệ thống trò chuyện bằng giọng nói: nghe người dùng nói, hiểu ý định, có thể gọi công cụ để lấy thông tin, rồi trả lời lại bằng giọng nói theo thời gian thực.

## Pipeline cascade STT LLM TTS hoạt động như thế nào?
Pipeline cascade gồm ba bước nối tiếp. Speech-to-Text chuyển giọng nói thành văn bản, mô hình ngôn ngữ LLM đọc văn bản và tạo câu trả lời, sau đó Text-to-Speech đọc câu trả lời thành giọng nói. Ưu điểm là dễ thay từng thành phần và dễ debug.

## Speech-to-Text STT là gì?
Speech-to-Text, hay nhận dạng giọng nói, là mô hình chuyển âm thanh thành văn bản. Ví dụ Whisper, GPT-4o Transcribe hoặc Deepgram Nova. Chất lượng STT ảnh hưởng trực tiếp tới việc agent hiểu đúng câu hỏi.

## Text-to-Speech TTS là gì?
Text-to-Speech là mô hình tổng hợp giọng nói từ văn bản. Có thể chỉnh giọng đọc, tốc độ và phong cách. TTS dạng streaming giúp phát âm thanh ngay khi có câu đầu tiên, giảm thời gian chờ.

## VAD phát hiện giọng nói là gì?
VAD, viết tắt của Voice Activity Detection, xác định lúc nào người dùng đang nói và lúc nào im lặng. Dự án này dùng Silero VAD. Tham số stop secs quyết định im lặng bao lâu thì coi là người dùng đã nói xong.

## Độ trễ latency trong voice agent là gì?
Độ trễ là khoảng thời gian từ lúc người dùng ngừng nói đến lúc nghe được âm thanh đầu tiên của bot. Hội thoại tự nhiên cần độ trễ dưới khoảng một giây. Độ trễ gồm thời gian chờ VAD, STT, thời gian ra token đầu tiên của LLM và thời gian ra âm thanh đầu tiên của TTS.

## Làm sao để giảm độ trễ?
Có thể giảm stop secs của VAD, chọn model LLM nhỏ và nhanh, giới hạn số token trả lời, dùng TTS streaming và đặt server gần người dùng. Đổi lại, stop secs quá nhỏ sẽ dễ cắt ngang khi người dùng ngập ngừng.

## Barge-in hay ngắt lời là gì?
Barge-in hay tính năng ngắt lời là khả năng người dùng nói chen ngang khi bot đang nói.
Khi phát hiện người dùng nói, bot dừng phát âm thanh và lắng nghe câu mới. Trong dự án này bật tắt bằng biến ALLOW INTERRUPTIONS.

## Function calling giúp gì cho voice agent?
Function calling cho phép LLM gọi công cụ như tra cứu tài liệu, kiểm tra đơn hàng hay đặt lịch. Nhờ vậy câu trả lời dựa trên dữ liệu thật thay vì mô hình tự đoán, giảm hiện tượng bịa thông tin.

## Pipecat là gì?
Pipecat là framework mã nguồn mở bằng Python để xây dựng voice agent thời gian thực. Pipecat ghép các thành phần như transport, STT, LLM, TTS thành một pipeline và hỗ trợ nhiều nhà cung cấp dịch vụ khác nhau.

## WebRTC transport là gì?
WebRTC transport truyền luồng âm thanh hai chiều qua trình duyệt. Dự án chạy tại localhost:7860/client, chỉ định máy tính và trình duyệt cần truy cập bằng địa chỉ localhost và cho phép quyền micro.

## Cách kết nối micro để dùng voice agent?
Người dùng bấm Connect trên trang localhost:7860/client rồi cho phép trình duyệt dùng micro. Nếu không nghe hoặc không ghi âm được, cần kiểm tra quyền micro và thiết bị đầu vào của hệ điều hành.

## Làm sao cấu hình voice agent bằng biến môi trường?
Cấu hình được đọc từ file .env. Có thể đặt tên agent, persona, ngôn ngữ, model, giọng đọc, tốc độ, ngưỡng VAD, số kết quả knowledge và đường dẫn tài liệu mà không cần sửa mã nguồn.

## Vì sao agent bắt buộc tìm knowledge base trước khi trả lời?
search_knowledge là công cụ tra cứu nguồn sự thật. Khi có kết quả, agent tổng hợp câu trả lời dựa trên mục được tìm thấy; khi found=false, agent phải từ chối thay vì tự suy đoán, tự đoán hoặc bịa thông tin.

## Thông tin ngoài knowledge base phải xử lý thế nào?
Với câu hỏi ngoài phạm vi, agent cần xin lỗi ngắn gọn, nói rằng chưa có thông tin trong tài liệu và đề nghị người dùng hỏi một chủ đề có trong knowledge base.

## OPENAI_API_KEY dùng để làm gì?
OPENAI_API_KEY xác thực các dịch vụ OpenAI như STT, LLM hoặc TTS khi provider tương ứng được chọn. Key chỉ đặt trong file .env và không được commit hoặc ghi vào transcript.

## Các provider STT và TTS nào dự án hỗ trợ?
Dự án hỗ trợ provider OpenAI và Deepgram cho STT, đồng thời hỗ trợ OpenAI và Cartesia cho TTS. Provider được chọn bằng STT_PROVIDER và TTS_PROVIDER trong file .env.

## Độ trễ STT LLM TTS được đo như thế nào?
TTFB được log theo từng giai đoạn STT, LLM và TTS. Độ trễ end-to-end đo từng giai đoạn từ khi VAD xác định người dùng ngừng nói đến khi loa phát ra âm thanh đầu tiên của bot.

## Khi nào dùng model LLM có max tokens nhỏ?
LLM_MAX_TOKENS thấp giúp rút ngắn câu trả lời và có thể giảm độ trễ, nhưng có thể làm câu trả lời thiếu chi tiết. Cần cân bằng giữa ngắn gọn, rõ ràng và thời gian phản hồi.

## Transcript của mỗi phiên lưu ở đâu?
Bot ghi các lượt hội thoại vào file logs/transcript-<session>.jsonl. Khi nộp bài, chỉ nên trích đoạn đã bỏ thông tin cá nhân vào tài liệu đánh giá, không commit toàn bộ file log.

## Có thể ngắt lời bot trong lúc bot đang nói không?
Barge-in được điều khiển bởi ALLOW_INTERRUPTIONS. Khi bật, người dùng nói chen ngang có thể dừng phát âm thanh để bot chuyển sang lắng nghe câu hỏi mới.

## Agent nên trả lời dài hay ngắn?
Agent voice nên ưu tiên câu ngắn, rõ ràng, không dùng markdown và nói đủ ý trong một lượt. Câu trả lời quá dài làm tăng độ trễ và khó theo dõi bằng tai.

## Khi lỗi API 401 hoặc 403 xảy ra thì làm gì?
HTTP 401 hoặc 403 cho thấy API key sai, thiếu quyền hoặc bị từ chối. Khi gặp lỗi 401 403 cần kiểm tra lại key trong .env, thu hồi key cũ nếu lộ và chọn provider tương ứng.

## Khi gặp lỗi API 429 hoặc timeout thì sao?
HTTP 429 cho thấy hết quota hoặc bị giới hạn tốc độ; timeout cho thấy nhà cung cấp hoặc mạng không phản hồi kịp. Có thể kiểm tra quota, thử lại sau hoặc chuyển provider, không được bịa câu trả lời thay cho dữ liệu.
