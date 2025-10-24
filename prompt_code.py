# Cấu hình
from openai import OpenAI

client = OpenAI(
  api_key="sk-T_2-s6z0Z8bBLQm-_QLyeg",
  base_url="https://api.thucchien.ai"
)

# Thực thi
response = client.chat.completions.create(
  model="gemini-2.5-pro",
  messages=[
      {
          "role": "system",
          "content": r"Bạn là một Data Analyst hãy dựa vào thông tin tôi đưa cho, sử dụng matplotlib, python để tạo thành biểu đồ trực quan hóa dữ liệu. Có thể sinh 1 hoặc nhiều biểu đồ"
      },
      {
          "role": "user",
          "content": r"""
Hiện có 18% doanh nghiệp Việt đã triển khai AI, tăng 39% so với năm trước. Tuy nhiên, phần lớn, tức 74% các đơn vị vẫn tập trung vào những ứng dụng cơ bản. Chỉ 35% startup và 11% doanh nghiệp lớn đang phát triển sản phẩm hoàn toàn mới dựa trên AI. Các doanh nghiệp đã ứng dụng AI ghi nhận tăng trưởng doanh thu trung bình 16% và kỳ vọng tiết kiệm chi phí khoảng 20%, cho thấy rõ tiềm năng kinh tế mà công nghệ này mang lại.
Các doanh nghiệp đã ứng dụng AI ghi nhận tăng trưởng doanh thu trung bình 16% và kỳ vọng tiết kiệm chi phí khoảng 20%, cho thấy rõ tiềm năng kinh tế mà công nghệ này mang lại.

"""
      }
  ]
)

print(response.choices[0].message.content)

