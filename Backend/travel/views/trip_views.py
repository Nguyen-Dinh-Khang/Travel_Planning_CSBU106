from rest_framework.views import APIView
from rest_framework import viewsets
from rest_framework.response import Response
from rest_framework import status
from rest_framework.permissions import IsAuthenticated, AllowAny
from rest_framework.decorators import permission_classes
from datetime import datetime, timedelta
from bson.decimal128 import Decimal128
import random
import json
import unicodedata
import re
import unidecode
import math
from travel.mongo import get_collection

from ..models import Location, TravelOutput, TravelInput
from ..serializers import *
from travel.services.restaurant_geo import get_restaurants_geo
from travel.services.hotel_geo import get_hotels_geo
from travel.services.attraction_geo import get_attractions_geo

# Có note hàm: CreateTravelPlanView(5 note), ViewPlanDetailView(2 note), EditPlanView(2 note)

# ---------------------------------------------------------------------------------------------------------------------------------
# -------------------------------------------------- HÀM HỖ TRỢ -------------------------------------------------------------------
# ---------------------------------------------------------------------------------------------------------------------------------
def find_similar_locations(search_term, threshold=0.6, limit=5):
    # Bổ sung logic tìm kiếm tên giống tương tự
    return []

def calculate_budget_breakdown(total_budget, num_people, num_days, **kwargs):
    # --- VALIDATE ---
    if num_days <= 0 or num_people <= 0:
        return {
            "food_budget": 0,
            "hotel_budget": 0,
            "other_budget": 0,
            "food_budget_level": 0,
            "hotel_budget_level": 0,
            "other_budget_level": 0
        }

    # --- % ---
    p_hotel = kwargs.get('percentage_hotel', 30) / 100
    p_food = kwargs.get('percentage_restaurant', 35) / 100
    p_other = kwargs.get('percentage_attraction', 30) / 100

    # --- TOTAL ---
    food_total = total_budget * p_food
    hotel_total = total_budget * p_hotel
    other_total = total_budget * p_other

    # --- PER DAY PER PERSON ---
    day_food_raw = food_total / num_days / num_people
    day_hotel_raw = hotel_total / num_days / num_people
    day_other_raw = other_total / num_days / num_people

    def get_price_level(amount):
        if amount <= 0:
            return 0
        return math.ceil(amount / 100000)

    return {
        "food_budget": int(food_total),
        "hotel_budget": int(hotel_total),
        "other_budget": int(other_total),
        "food_budget_level": get_price_level(day_food_raw),
        "hotel_budget_level": get_price_level(day_hotel_raw),
        "other_budget_level": get_price_level(day_other_raw)
    }

def is_available_dict(place_dict, check_date, session=None):
    if not place_dict:
        return False

    try:
        off_dates = place_dict.get('off_dates') or []
        off_weekdays = place_dict.get('off_weekdays') or []
        active_hours = place_dict.get('active_hours') or []

        # --- DATE ---
        if check_date.strftime('%d-%m') in off_dates:
            return False

        # --- WEEKDAY ---
        weekday_map = {
            1: 1,   # Sunday
            2: 2,  
            3: 3,
            4: 4,
            5: 5,
            6: 6,
            7: 7,   # Saturday
            
        }

        mapped_day = weekday_map.get(check_date.weekday())
        if mapped_day in off_weekdays:
            return False

        # --- SESSION ---
        if session is not None:
            if not isinstance(active_hours, list):
                return False

            if active_hours and 0 not in active_hours and session not in active_hours:
                return False

        return True

    except Exception as e:
        print("ERROR is_available_dict:", e)
        print("DATA:", place_dict)
        return False

# Chỗ này có thể thêm ngày off để frontend kiểm tra khi người dùng chuyển địa điểm
def format_for_fe_dict(obj_dict):
    if not obj_dict:
        return None

    return {
        "id": str(obj_dict.get('id')),
        "name": obj_dict.get('name', ''),
        "has_surge_price": obj_dict.get('has_surge_price', False),
        "img": obj_dict.get('image') or obj_dict.get('img'),
        "tag": obj_dict.get('type', [])  # 🔥 CHUẨN HÓA
    }

def parse_dates(data):
    dep = data['departure_date']
    ret = data['return_date']

    if isinstance(dep, str):
        dep = datetime.strptime(dep, '%Y-%m-%d').date()
    if isinstance(ret, str):
        ret = datetime.strptime(ret, '%Y-%m-%d').date()

    num_days = (ret - dep).days + 1
    return dep, ret, num_days

def resolve(data):
    center_coords = None
    radius = 5000
    main_location_name = ""

    location_str = data.get('location', "").strip()

    if location_str:
        clean_location = unidecode.unidecode(location_str).lower()
        location_obj = Location.objects.filter(
            search_name__icontains=clean_location
        ).first()

        if not location_obj:
            return None, None, None

        return (
            location_obj.coordinate.get('coordinates'),
            location_obj.suggested_radius,
            location_obj.name,
        )

    area_id = str(data.get('area'))
    area_obj = Location.objects.filter(id=area_id).first()

    if not area_obj:
        return None, None, None

    return (
        area_obj.coordinate.get('coordinates'),
        area_obj.suggested_radius,
        area_obj.name,
    )

def fetch(center_coords, radius, budget_info, data, num_days):
    restaurants = get_restaurants_geo(
        center_coords=center_coords,
        radius=radius,
        f_level=budget_info["food_budget_level"],
        food_types=data.get('food_type', []),
        limit=num_days * 10
    )

    hotels = get_hotels_geo(
        center_coords=center_coords,
        radius=radius,
        h_level=budget_info["hotel_budget_level"],
        acc_type=data.get('accommodation_type'),
        limit=20
    )

    attractions = get_attractions_geo(
        center_coords=center_coords,
        radius=radius,
        a_level=budget_info["other_budget_level"],
        travel_styles=data.get('travel_style', []),
        limit=num_days * 10
    )

    return restaurants, hotels, attractions

def to_float(value):
    if isinstance(value, Decimal128):
        return float(value.to_decimal())
    return float(value)
# ---------------------------------------------------------------------------------------------------------------------------------
# ---------------------------------------------------------------------------------------------------------------------------------


# Khang đã sửa hàm và check rồi
class GetAreasView(APIView):
    """
    4.5: Gửi location kèm id
    Khi user bấm vào nút lập kế hoạch thì sẽ lấy ds areas.
    """

    def get(self, request):
        try:
            areas = Location.objects.filter(is_city=1)
            area_dict = {area.name: str(area.id) for area in areas}
            return Response({"area": area_dict}, status=status.HTTP_200_OK)
        except Exception as e:
            return Response({'success': False, 'message': str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

# Khang đã sửa hàm và check rồi
class CreateTravelPlanView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        try:
            data = request.data
            # 1. Kiểm tra field bắt buộc (đã thêm các trường percentage)
            required_fields = [
                'budget', 'num_people', 'area', 'departure_date', 'return_date',
                'percentage_hotel', 'percentage_restaurant', 'percentage_attraction'
            ]
            for field in required_fields:
                if field not in data:
                    return Response({'success': False, 'message': f'Thiếu: {field}'}, status=status.HTTP_400_BAD_REQUEST)


            # 2. Xử lý ngày tháng
            departure_date, return_date, num_days = parse_dates(data)
            '''
            Dữ liệu trả về:
            departure_date = 2026-06-01, 
            return_date = 2026-06-04, 
            num_days = 4
            '''


            # 3. Xác định tọa độ trung tâm, bán kính và tên địa điểm chính
            center_coords, radius, main_location_name = resolve(data)
            '''
            Dữ liệu trả về:
            center_coords = [108.4385, 11.9425], 
            radius = 800, 
            main_location_name = Chợ Đà Lạt
            '''


            # 4. Tính toán ngân sách
            budget_info = calculate_budget_breakdown(
                total_budget=float(data['budget']), 
                num_people=int(data['num_people']), 
                num_days=num_days,
                percentage_hotel=data.get('percentage_hotel', 30),
                percentage_restaurant=data.get('percentage_restaurant', 35),
                percentage_attraction=data.get('percentage_attraction', 30)
            )
            '''
            Dữ liệu trả về:
            "food_budget": int(food_total),
            "hotel_budget": int(hotel_total),
            "other_budget": int(other_total),
            "food_budget_level": get_price_level(day_food_raw),
            "hotel_budget_level": get_price_level(day_hotel_raw),
            "other_budget_level": get_price_level(day_other_raw)
            '''


            # 5. Lọc dữ liệu từ DB (Query tối ưu hóa)
            raw_restaurants, raw_hotels, raw_attractions = fetch(center_coords, radius, budget_info, data, num_days)
            '''
            Dữ liệu trả về:
            raw_restaurants = list
            raw_hotels = list
            raw_attractions = list
            '''


            # 6. Phân bổ Schedule (Chia đều danh sách đã lọc)
            schedule = []
            used_ids = set()  # dùng string id

            # =========================
            # 1. BUILD SCHEDULE
            # =========================
            for i in range(num_days):
                curr_date = departure_date + timedelta(days=i)

                day_meals = {"Breakfast": None, "Lunch": None, "Dinner": None}


                # --- RESTAURANT ---
                for session_name, session_id in [("Breakfast", 1), ("Lunch", 2), ("Dinner", 3)]:
                    for res in raw_restaurants:
                        res_id = res.get("id")
                        if not res_id:
                            continue


                        if res_id not in used_ids and is_available_dict(res, curr_date, session_id):
                            day_meals[session_name] = format_for_fe_dict(res)
                            used_ids.add(res_id)
                            break

                
                # --- ATTRACTION ---
                day_places = []
                for attr in raw_attractions:
                    attr_id = attr.get("id")
                    if not attr_id:
                        continue


                    if attr_id not in used_ids and is_available_dict(attr, curr_date):
                        day_places.append(format_for_fe_dict(attr))
                        used_ids.add(attr_id)

                        if len(day_places) >= 2:
                            break

                schedule.append({
                    "Date": str(curr_date),
                    "Breakfast": day_meals["Breakfast"],
                    "Lunch": day_meals["Lunch"],
                    "Dinner": day_meals["Dinner"],
                    "Place": day_places
                })


            # =========================
            # 2. HOTEL (không cần used_ids)
            # =========================
            final_hotels = [
                format_for_fe_dict(h)
                for h in raw_hotels
                if is_available_dict(h, departure_date)
            ][:10]


            # =========================
            # 3. POOL RESTAURANT
            # =========================
            pool_res_breakfast = [
                format_for_fe_dict(r)
                for r in raw_restaurants
                if r.get("id") not in used_ids and is_available_dict(r, departure_date, 1)
            ]

            pool_res_lunch = [
                format_for_fe_dict(r)
                for r in raw_restaurants
                if r.get("id") not in used_ids and is_available_dict(r, departure_date, 2)
            ]

            pool_res_dinner = [
                format_for_fe_dict(r)
                for r in raw_restaurants
                if r.get("id") not in used_ids and is_available_dict(r, departure_date, 3)
            ]


            # =========================
            # 4. POOL ATTRACTION
            # =========================
            pool_attractions = [
                format_for_fe_dict(a)
                for a in raw_attractions
                if a.get("id") not in used_ids and is_available_dict(a, departure_date)
            ]


            # 7. Lưu thông tin vào TravelInput
            travel_input = TravelInput.objects.create(
                budget=data['budget'],
                num_people=data.get('num_people', 1), # Sử dụng .get() để lấy default nếu data không có
                area=str(data['area']), # Trong Model bạn đặt tên là 'area', không phải 'area_id'
                departure_date=departure_date,
                return_date=return_date,
                
                # Lưu các phần trăm ngân sách (nếu có trong data, nếu không sẽ dùng default của Model)
                percentage_hotel=data.get('percentage_hotel', 30),
                percentage_restaurant=data.get('percentage_restaurant', 35),
                percentage_attraction=data.get('percentage_attraction', 30),

                # Lưu các trường thông tin thêm
                location=data.get('location'),
                travel_style=data.get('travel_style', []),
                food_type=data.get('food_type', []),
                accommodation_type=data.get('accommodation_type', [])
            )


            # 8. Trả về kết quả
            return Response({
                'success': True,
                "summary_info": {
                    "hotel": final_hotels[0] if final_hotels else None,
                    "main_location": main_location_name,
                },
                "budget_breakdown": {
                    "food": budget_info["food_budget"],
                    "hotel": budget_info["hotel_budget"],
                    "other": budget_info["other_budget"]
                },
                "schedule": schedule,
                "hotels": final_hotels,
                "restaurants_breakfast": pool_res_breakfast,
                "restaurants_lunch": pool_res_lunch,
                "restaurants_dinner": pool_res_dinner,
                "attractions": pool_attractions,
                "can_change": True,
                "input_id": travel_input.id
            }, status=status.HTTP_200_OK)

        except Exception as e:
            import traceback
            traceback.print_exc()
            return Response({'success': False, 'message': str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)




# Khang đã sửa hàm và check rồi
class GetTravelHistoryView(APIView):
    """
    7: Lấy lịch sử theo ngày tạo mới đến cũ của user id
    """
    permission_classes = [IsAuthenticated]
    
    def get(self, request):
        history = TravelOutput.objects.filter(user=request.user).order_by('-created_at')

        data = [{
            "id": str(item.id),
            "end_day": (
                item.itinerary[-1].get('Date')
                if item.itinerary and item.itinerary[-1].get('Date')
                else None
            ),
            "location": (
                item.summary_info.get('summary_info', {}).get('main_location', '')
                if item.summary_info else ''
            )
        } for item in history]
        return Response({"data": data}, status=status.HTTP_200_OK)


# Khang đã sửa hàm này nhưng chưa có hàm lập kế hoạch nên để đây check sau
class ViewPlanDetailView(APIView):
    """
    8: Xem chi tiết kế hoạch (can_change=False)
    """

    def get(self, request, plan_id):
        try:
            plan = TravelOutput.objects.get(id=plan_id)
            
            # 1. Lấy object TravelInput
            input_obj = TravelInput.objects.get(id=plan.input_id)
            
            # 2. CHUYỂN ĐỔI: Dùng Serializer để biến object thành data (dict)
            input_serializer = TravelInputSerializer(input_obj)

            return Response({
                "budget_breakdown": plan.summary_info.get("budget_breakdown"),
                "summary_info": plan.summary_info.get("summary_info"),
                "schedule": plan.itinerary,
                "input": input_serializer.data,
                "can_change": False
            }, status=status.HTTP_200_OK)
        except TravelOutput.DoesNotExist:
            return Response({"success": False, "message": "Không tìm thấy plan"}, status=status.HTTP_404_NOT_FOUND)
        except TravelInput.DoesNotExist:
            return Response({"success": False, "message": "Không tìm thấy input của plan"}, status=status.HTTP_404_NOT_FOUND)


# Khang đã sửa hàm này nhưng chưa có hàm lập kế hoạch nên để đây check sau
class EditPlanView(APIView):
    """
    9: Chỉnh sửa kế hoạch (can_change=True, tái xử lý từ TravelInput)
    """
    permission_classes = [AllowAny]

    def get(self, request, plan_id):
        try:
            # 1. Lấy thông tin từ database
            plan_output = TravelOutput.objects.get(id=plan_id)
            input_plan = TravelInput.objects.get(id=plan_output.input_id)
            
            # Chuyển đổi object TravelInput thành dictionary để dùng lại logic cũ
            # Giả sử các field trong DB tương ứng với các key trong data request cũ
            data = {
                'budget': to_float(input_plan.budget),
                'num_people': input_plan.num_people,
                'area': input_plan.area,
                'departure_date': input_plan.departure_date,
                'return_date': input_plan.return_date,
                'percentage_hotel': input_plan.percentage_hotel,
                'percentage_restaurant': input_plan.percentage_restaurant,
                'percentage_attraction': input_plan.percentage_attraction,

                'location': input_plan.location or "",
                'travel_style': input_plan.travel_style or [],
                'food_type': input_plan.food_type or [],
                'accommodation_type': input_plan.accommodation_type or []
            }
            

            # 2. Xử lý ngày tháng
            departure_date, return_date, num_days = parse_dates(data)
            '''
            Dữ liệu trả về:
            departure_date = 2026-06-01, 
            return_date = 2026-06-04, 
            num_days = 4
            '''
            

            # 3. Xác định tọa độ trung tâm, bán kính và tên địa điểm chính
            center_coords, radius, main_location_name = resolve(data)
            '''
            Dữ liệu trả về:
            center_coords = [108.4385, 11.9425], 
            radius = 800, 
            main_location_name = Chợ Đà Lạt
            '''
            

            # 4. Tính toán ngân sách
            budget_info = calculate_budget_breakdown(
                total_budget = to_float(data['budget']),
                num_people=int(data['num_people']), 
                num_days=num_days,
                percentage_hotel=data.get('percentage_hotel', 30),
                percentage_restaurant=data.get('percentage_restaurant', 35),
                percentage_attraction=data.get('percentage_attraction', 30)
            )
            '''
            Dữ liệu trả về:
            "food_budget": int(food_total),
            "hotel_budget": int(hotel_total),
            "other_budget": int(other_total),
            "food_budget_level": get_price_level(day_food_raw),
            "hotel_budget_level": get_price_level(day_hotel_raw),
            "other_budget_level": get_price_level(day_other_raw)
            '''

            
            # 5. Lọc dữ liệu từ DB (Query tối ưu hóa)
            raw_restaurants, raw_hotels, raw_attractions = fetch(center_coords, radius, budget_info, data, num_days)
            '''
            Dữ liệu trả về:
            raw_restaurants = list
            raw_hotels = list
            raw_attractions = list
            '''
            

            # 6. Xử lí trùng lặp với dữ liệu có sẵn
            # Tập hợp các ID đã dùng để tìm kiếm nhanh (O(1) complexity)
            used_ids = set()

            # A. Lấy Hotel ID từ summary_info (Giữ nguyên logic cũ đã chốt)
            full_summary = plan_output.summary_info or {}
            inner_summary = full_summary.get('summary_info', {})
            current_hotel_obj = inner_summary.get('hotel') if isinstance(inner_summary, dict) else None
            
            current_hotel_id = None
            if isinstance(current_hotel_obj, dict) and current_hotel_obj.get('id'):
                current_hotel_id = str(current_hotel_obj['id'])
                used_ids.add(current_hotel_id)

            # B. Lấy ID từ itinerary (Theo cấu trúc mới: Breakfast, Lunch, Dinner, Place)
            itinerary_data = plan_output.itinerary or []
            
            for day_info in itinerary_data:
                # 1. Lấy ID từ các bữa ăn (Nằm trực tiếp trong day_info)
                # Viết hoa chữ cái đầu theo cấu trúc mới của bạn: Breakfast, Lunch, Dinner
                for meal_key in ['Breakfast', 'Lunch', 'Dinner']:
                    m_obj = day_info.get(meal_key)
                    if isinstance(m_obj, dict) and m_obj.get('id'):
                        used_ids.add(str(m_obj['id']))
                
                # 2. Lấy ID từ các địa điểm tham quan (Field "Place" là một list các obj)
                places = day_info.get('Place', [])
                if isinstance(places, list):
                    for p_obj in places:
                        if isinstance(p_obj, dict) and p_obj.get('id'):
                            used_ids.add(str(p_obj['id']))

            # Bắt đầu lọc trùng nhau và sắp xếp dữ liệu
            def get_obj_id(item):
                if isinstance(item, dict):
                    return str(item.get('id'))
                return str(getattr(item, 'id', ''))

            # Lọc Nhà hàng và Điểm tham quan (Loại bỏ tất cả những gì đã nằm trong used_ids)
            filtered_restaurants = [r for r in raw_restaurants if get_obj_id(r) not in used_ids]
            filtered_attractions = [a for a in raw_attractions if get_obj_id(a) not in used_ids]

            # Pool ăn sáng (Lấy từ danh sách đã lọc trùng)
            pool_res_breakfast = [
                format_for_fe_dict(r) for r in filtered_restaurants
                if is_available_dict(r, departure_date, 1)
            ]

            # Pool ăn trưa
            pool_res_lunch = [
                format_for_fe_dict(r) for r in filtered_restaurants
                if is_available_dict(r, departure_date, 2)
            ]

            # Pool ăn tối
            pool_res_dinner = [
                format_for_fe_dict(r) for r in filtered_restaurants
                if is_available_dict(r, departure_date, 3)
            ]

            # Pool địa điểm tham quan (Chỉ cần format lại)
            pool_attractions = [format_for_fe_dict(a) for a in filtered_attractions]

            # Xử lý Khách sạn (Như cũ: Tách riêng cái đang chọn và format phần còn lại)
            other_hotels = [
                format_for_fe_dict(h) for h in raw_hotels 
                if get_obj_id(h) != current_hotel_id
            ]
            
            final_hotels = []
            if current_hotel_obj:
                final_hotels.append(format_for_fe_dict(current_hotel_obj))
            final_hotels.extend(other_hotels)

            # 6. Trả về kết quả
            return Response({
                'success': True,
                "summary_info": {
                    "hotel": final_hotels[0] if final_hotels else None,
                    "main_location": main_location_name,
                },
                "budget_breakdown": {
                    "food": budget_info["food_budget"],
                    "hotel": budget_info["hotel_budget"],
                    "other": budget_info["other_budget"]
                },
                "schedule": plan_output.itinerary,
                "hotels": final_hotels,
                "restaurants_breakfast": pool_res_breakfast,
                "restaurants_lunch": pool_res_lunch,
                "restaurants_dinner": pool_res_dinner,
                "attractions": pool_attractions,
                "can_change": True,
                "input": data,
                "plan_id": plan_id,
                "input_id": plan_output.input_id
            }, status=status.HTTP_200_OK)

        except TravelOutput.DoesNotExist:
            return Response({'success': False, 'message': 'Không tìm thấy kế hoạch (Output)'}, status=status.HTTP_404_NOT_FOUND)
        except TravelInput.DoesNotExist:
            return Response({'success': False, 'message': 'Không tìm thấy dữ liệu đầu vào (Input)'}, status=status.HTTP_404_NOT_FOUND)
        except Exception as e:
            print("🔥 ERROR:", e)
            import traceback
            traceback.print_exc()
            return Response({'success': False, 'message': str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
        

# Khang đã sửa hàm này nhưng chưa có hàm lập kế hoạch nên để đây check sau
class TravelOutputViewSet(viewsets.ModelViewSet):
    serializer_class = TravelOutputSerializer
    permission_classes = [IsAuthenticated]

    # 🔒 Chỉ lấy data của chính user
    def get_queryset(self):
        return TravelOutput.objects.filter(user=self.request.user).order_by('-created_at')

    # 🔥 Quan trọng: truyền request vào serializer context
    def get_serializer_context(self):
        context = super().get_serializer_context()
        context.update({
            "request": self.request
        })
        return context

    

