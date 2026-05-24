import requests
import json

def print_travel_plan(data):
    print("\n" + "═" * 50)
    print(f"🚀 TEST THÀNH CÔNG! - ID: {data['input_id']}")
    print(f"📍 Địa điểm chính: {data['Summary_info']['Main_location']}")
    print(f"🏨 Khách sạn tiêu biểu: {data['Summary_info']['Hotel']['name'] if data['Summary_info']['Hotel'] else 'N/A'}")
    print("═" * 50)

    # 1. In ngân sách
    budget = data['budget_breakdown']
    print(f"💰 NGÂN SÁCH: Ăn uống: {budget['food']:,}đ | Khách sạn: {budget['hotel']:,}đ | Khác: {budget['other']:,}đ")
    print("-" * 50)

    # 2. In lịch trình chi tiết
    print("📅 LỊCH TRÌNH CHI TIẾT:")
    for day in data['schedule']:
        print(f"\n[ Ngày: {day['Date']} ]")
        print(f"  🍳 Sáng:  {day['Breakfast']['name'] if day['Breakfast'] else '---'}")
        print(f"  🍱 Trưa:  {day['Lunch']['name'] if day['Lunch'] else '---'}")
        print(f"  🍲 Tối:   {day['Dinner']['name'] if day['Dinner'] else '---'}")
        
        places = ", ".join([p['name'] for p in day['Place']]) if day['Place'] else "---"
        print(f"  🎡 Chơi:  {places}")

    print("-" * 50)

    # 3. In kho dự phòng (chỉ in số lượng để kiểm tra pool)
    print("📦 KHO DỰ PHÒNG (Dùng để đổi):")
    print(f"  🏠 Hotels: {len(data['hotels'])} | 🥪 Sáng: {len(data['restaurants_breakfast'])}")
    print(f"  🍜 Trưa: {len(data['restaurants_lunch'])} | 🍛 Tối: {len(data['restaurants_dinner'])}")
    print(f"  🏟️ Attractions: {len(data['attractions'])}")
    print("═" * 50 + "\n")

def CreateTravelPlanView():
    # 1. Cấu hình URL (Đảm bảo server của bạn đang chạy: python manage.py runserver)
    url = "http://127.0.0.1:8000/travel/plan/"

    # 2. Nhập input một lần duy nhất tại đây
    payload = {
        # --- Bắt buộc (Mandatory) ---
        "budget": 6000000.0,                # float
        "num_people": 2,                    # int
        "area": "12",                       # string
        "departure_date": "2026-06-01",     # Date (YYYY-MM-DD)
        "return_date": "2026-06-04",        # Date (YYYY-MM-DD)
        "percentage_hotel": 30,             # int
        "percentage_restaurant": 30,        # int
        "percentage_attraction": 30,        # int

        # --- Tùy chọn (Option) - Dạng List [int, int, ...] ---
        "location": " Chợ đà lạt ",
        "travel_style": [],             # List int (VD: Nghỉ dưỡng + Sang trọng)
        "food_type": [],             # List int (VD: Hải sản + Đồ nướng + Local)
        "accommodation_type": []           # List int (VD: Chỉ chọn Homestay)
    }

    print(f"--- Đang gửi request tới: {url} ---")
    
    try:
        # 3. Gửi request POST
        response = requests.post(url, json=payload)
        
        # 4. Kiểm tra kết quả trả về
        if response.status_code == 200:
            data = response.json()

            
            print_travel_plan(data)
            
        else:
            print(f"\n❌ TEST THẤT BẠI!")
            print(f"Mã lỗi: {response.status_code}")
            print(f"Nội dung lỗi: {response.text}")

    except Exception as e:
        print(f"❌ Không thể kết nối tới Server: {e}")




if __name__ == "__main__":
    CreateTravelPlanView()