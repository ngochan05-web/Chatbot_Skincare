"""System messages only. Never appended to the immutable QA knowledge base."""
OUT_OF_SCOPE = 'Mình hỗ trợ thông tin về thành phần mỹ phẩm và chăm sóc da. Bạn có câu hỏi nào về những chủ đề này không?'
PRODUCT_CLARIFY = 'Mình thấy tên sản phẩm này được nhắc trong dữ liệu. Bạn muốn tìm hiểu công dụng, cách dùng hay độ phù hợp của sản phẩm này?'
ASPECT_CLARIFY = 'Bạn muốn hỏi rõ điều gì về trường hợp này: tác dụng, cách dùng hay phản ứng của da?'
NO_MATCH = 'Mình chưa tìm thấy câu trả lời phù hợp trong dữ liệu hiện có.'
PROFESSIONAL = 'Vấn đề bạn đang gặp cần được bác sĩ da liễu thăm khám và đánh giá trực tiếp. Mình hiện chỉ hỗ trợ tra cứu thông tin chăm sóc da và thành phần mỹ phẩm, nên chưa thể chẩn đoán hoặc đề xuất phương pháp điều trị riêng cho bạn. Bạn nên đến cơ sở y tế hoặc gặp bác sĩ da liễu để được tư vấn phù hợp nhé!'
EMERGENCY = 'Đây có thể là tình trạng khẩn cấp. Bạn cần được hỗ trợ y tế ngay; hãy gọi cấp cứu địa phương hoặc nhờ người bên cạnh hỗ trợ ngay bây giờ.'
CLARIFY = 'Bạn có thể cho mình biết rõ hơn tên thành phần, sản phẩm hoặc vấn đề về da bạn đang quan tâm không?'
INCOMPLETE = 'Mình chưa tìm thấy đủ thông tin để trả lời toàn bộ câu hỏi. Phần chưa có thông tin phù hợp: {missing}. Bạn vui lòng tách từng ý để mình tra cứu nhé!'
GREETING = 'Bạn muốn tìm hiểu về thành phần mỹ phẩm hoặc chăm sóc da?'
HELP = 'Hãy nhập câu hỏi cụ thể về thành phần hoặc chăm sóc da. Mình chỉ trả lời khi tìm được thông tin phù hợp trong dữ liệu hiện có.'


def insufficient(question):
    question=question.strip().rstrip('?! .')
    question=question[:1].lower()+question[1:]
    return 'Mình chưa có đủ thông tin trong dữ liệu hiện có để trả lời '+question+'.'
