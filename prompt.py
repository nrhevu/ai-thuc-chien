# Cấu hình
from openai import OpenAI

client = OpenAI(
  api_key="sk-T_2-s6z0Z8bBLQm-_QLyeg",
  base_url="https://api.thucchien.ai"
)

# Thực thi
response = client.chat.completions.create(
  model="gemini-2.5-flash",
  messages=[
      {
          "role": "system",
          "content": r"Bạn là một người viết kịch bản cho chương trình bản tin nhanh, giọng văn phóng sự, khách quan, vắn tắt. Hãy dựa trên thông tin sau, để sinh cho tôi một kịch bản ngắn cho một video khoảng 16s, khoảng 200-300 từ."
      },
      {
          "role": "user",
          "content": r"""
CUỘC THI “AI THỰC CHIẾN” KHUẤY ĐỘNG KHÔNG KHÍ TẠI BÁCH KHOA HÀ NỘI

Thứ tư - 17/09/2025 10:00
     
Cuộc thi “AI thực chiến” khuấy động không khí tại Bách khoa Hà Nội
Ngày 16/9, tại Đại học Bách khoa Hà Nội đã diễn ra Lễ phát động cuộc thi “AI thực chiến” khu vực miền Bắc. Chương trình do Trung tâm Dữ liệu Quốc gia, Hiệp hội Dữ liệu Quốc gia, Đài Truyền hình Việt Nam và Techcombank đồng tổ chức. Sự kiện đã thu hút sự tham gia của gần 2.000 sinh viên Bách khoa Hà Nội cùng đông đảo bạn trẻ yêu công nghệ.

Sự kiện nằm trong khuôn khổ Unitour 2025, được thiết kế nhằm truyền cảm hứng và lan tỏa tinh thần “AI thực chiến”. Chuỗi hoạt động khuyến khích sinh viên ứng dụng công nghệ để giải quyết các vấn đề thực tế, đồng thời thu hẹp khoảng cách giữa giảng đường và doanh nghiệp thông qua kết nối với các chuyên gia AI, dữ liệu và công nghệ sáng tạo. 

Bên cạnh đó, chương trình còn cung cấp cho sinh viên những kỹ năng cần thiết để tự tin tham gia cuộc thi, xây dựng cộng đồng AI trẻ năng động, bền vững – nền tảng cho hệ sinh thái công nghệ Việt Nam trong tương lai.

Tại Lễ phát động, GS. Lê Anh Tuấn – Bí thư Đảng ủy, Chủ tịch Hội đồng Đại học Bách khoa Hà Nội nhấn mạnh: “Cuộc thi không chỉ đơn thuần là một sân chơi học thuật mà còn là cơ hội để sinh viên thể hiện khả năng sáng tạo, giải quyết vấn đề thông qua công nghệ AI.”

Lãnh đạo Đại học cũng khẳng định, Đại học Bách khoa Hà Nội luôn coi trọng việc tạo ra môi trường học tập, nghiên cứu và sáng tạo để sinh viên được thỏa sức khám phá, phát triển ý tưởng mới. Nhà trường khuyến khích sinh viên không ngừng đặt câu hỏi, thử thách bản thân trước những vấn đề thực tiễn, từ đó biến tri thức thành hành động.
"""
      }
  ]
)

print(response.choices[0].message.content)

