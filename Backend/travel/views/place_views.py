from rest_framework.views import APIView
from rest_framework import viewsets
from rest_framework.response import Response
from rest_framework import status
import traceback
from rest_framework.permissions import IsAuthenticatedOrReadOnly, IsAuthenticated, AllowAny
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied
from django.utils import timezone
from datetime import datetime
import random
from django.db.models import Q
import uuid

from ..models import Location, Restaurant, Hotel, Attraction, Discount, Dish, RoomTypePrice, Comment
from ..serializers import RestaurantSerializer, HotelSerializer, AttractionSerializer
from travel.services.place_service import *

# Có note ở: PlaceBrowseView(1 note)

# My location:
class MyPlaceDetailView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        user = request.user
        
        # Mapping để code sạch và dễ quản lý
        location_map = {
            'RESTAURANT': ('owned_restaurant', RestaurantSerializer),
            'ACCOMMODATION': ('owned_hotel', HotelSerializer),
            'ENTERTAINMENT': ('owned_attraction', AttractionSerializer),
        }

        config = location_map.get(user.type_location)

        if not config:
            return Response({"detail": f"Loại tài khoản '{user.type_location}' không hỗ trợ quản lý địa điểm."}, status=400)

        related_name, serializer_class = config
        
        # Lấy Manager (tập hợp các địa điểm)
        manager = getattr(user, related_name, None)
        
        # Lấy địa điểm đầu tiên từ tập hợp đó
        place = manager.first() if manager else None

        if not place:
            return Response({"detail": "Bạn chưa tạo thông tin địa điểm nào."}, status=404)

        # Bây giờ 'place' đã là một object cụ thể, Serializer sẽ chạy đúng
        serializer = serializer_class(place)
        return Response(serializer.data)


# Vận hành ModelViewSet cho mục #10 (Tạo địa điểm)
class PlaceBaseViewSet(viewsets.ModelViewSet):
    """
    10: Tạo địa điểm và CRUD
    Dùng chung ModelViewSet cho Restaurant, Hotel, Attraction
    Tự động gán user request vào field user_id (giả lập owner).
    """
    permission_classes = [IsAuthenticatedOrReadOnly]
    lookup_field = "business_id" 
    lookup_url_kwarg = "business_id"

    def perform_create(self, serializer):
        # 10: Tạo địa điểm, owner được tự động lấy từ request, user không thể gửi tự chỉnh
        serializer.save(owner=self.request.user)

    def perform_update(self, serializer):
        # 10.1: Chỉnh sửa địa điểm (Chỉ owner mới được sửa)
        if self.get_object().owner != self.request.user:
            raise PermissionDenied("Chỉ chủ sở hữu (owner) mới có quyền chỉnh sửa địa điểm.")
        serializer.save()

    def perform_destroy(self, instance):
        if instance.owner != self.request.user:
            raise PermissionDenied("Chỉ chủ sở hữu (owner) mới có quyền xóa địa điểm.")
        instance.delete()

    # 10.5: Thêm/Sửa/Xóa discount
    @action(detail=True, methods=['post', 'put', 'delete'], url_path='discounts')
    def manage_discounts(self, request, business_id=None):
        instance = self.get_object()
        if instance.owner != request.user:
            return Response({"success": False, "message": "Bạn không phải owner, không thể thao tác discount."}, status=status.HTTP_403_FORBIDDEN)
        

        if request.method == 'POST':
            # Create discount
            data = request.data
            print(data)
            try:
                start_date = datetime.strptime(data.get('start_date'), '%Y-%m-%d').date()
                end_date = datetime.strptime(data.get('end_date'), '%Y-%m-%d').date()

                discount = {
                    "discount_id": str(uuid.uuid4()),
                    "title": data.get('title'),
                    "percent": int(data.get('percent', 0)),
                    "description": data.get('description', ''),
                    "start_date": start_date,
                    "end_date": end_date,
                }

                # print("BEFORE:", instance.discounts)

                discounts = instance.discounts or []
                discounts.append(discount)

                instance.discounts = discounts

                # print("AFTER:", instance.discounts)

                instance.save()

                # load lại từ DB
                # instance.refresh_from_db()
                # print("DB:", instance.discounts)

                return Response({"discount": {
                    **discount,
                    "discount_id": str(discount["discount_id"]),
                    "start_date": str(discount["start_date"]),
                    "end_date": str(discount["end_date"]),
                }}, status=status.HTTP_200_OK)
            except Exception as e:
                return Response({"success": False, "message": str(e)}, status=status.HTTP_400_BAD_REQUEST)


        elif request.method == 'PUT':
            # Edit discount
            d_id = request.data.get('discount_id')
            for d in instance.discounts:
                if str(d.get("discount_id")) == str(d_id):
                    d["title"] = request.data.get('title', d.get("title"))
                    
                    if 'percent' in request.data:
                        d["percent"] = int(request.data.get('percent'))

                    d["description"] = request.data.get('description', d.get("description"))

                    if 'start_date' in request.data:
                        d["start_date"] = datetime.strptime(request.data.get('start_date'), '%Y-%m-%d').date()

                    if 'end_date' in request.data:
                        d["end_date"] = datetime.strptime(request.data.get('end_date'), '%Y-%m-%d').date()

                    instance.discounts = instance.discounts  # 👈 ép Django detect change
                    instance.save()

                    return Response({"success": True}, status=200)
                        

        elif request.method == 'DELETE':
            d_id = request.data.get('discount_id')
            instance.discounts = [
                d for d in instance.discounts 
                if str(d.get("discount_id")) != str(d_id)
            ]
            instance.save()
            return Response({"success": True, "message": "Xóa giảm giá thành công"}, status=status.HTTP_200_OK)


    # 10.9: Thêm comment
    @action(detail=True, methods=['post'], url_path='comments')
    def add_comment(self, request, business_id=None):
        instance = self.get_object()
        if not request.user.is_authenticated:
            return Response({"success": False, "message": "Bạn cần đăng nhập để bình luận."}, status=status.HTTP_401_UNAUTHORIZED)
            
        try:
            comment = {
                "comment_id": str(uuid.uuid4()),
                "user_id": str(request.user.id),
                "commenter": request.user.username or "Khách",
                "content": request.data.get('content', ''),
                "date": timezone.now(),  # 👈 aware datetime
            }

            comments = instance.comments or []
            comments.append(comment)

            instance.comments = comments
            instance.save()
            return Response({"success": True}, status=status.HTTP_200_OK)
        except Exception as e:
            return Response({"success": False, "message": str(e)}, status=status.HTTP_400_BAD_REQUEST)


    # 11: Đánh giá sao
    @action(detail=True, methods=['post'], url_path='rate')
    def rate_star(self, request, business_id=None):
        instance = self.get_object()
        try:
            star = float(request.data.get('star', 0))
            if not (0 <= star <= 5):
                return Response({"success": False, "message": "Số sao đánh giá phải từ 0 đến 5"}, status=status.HTTP_400_BAD_REQUEST)
                
            # Cập nhật số liệu rating trung bình và lượt đánh giá
            new_rating = ((instance.rating * instance.review_count) + star) / (instance.review_count + 1)
            instance.rating = round(new_rating, 2)
            instance.review_count += 1
            instance.save()
            
            return Response({"success": True, "message": f"Cập nhật rating thành công: {instance.rating}"}, status=status.HTTP_200_OK)
        except Exception as e:
            return Response({"success": False, "message": f"Sai định dạng dữ liệu: {str(e)}"}, status=status.HTTP_400_BAD_REQUEST)

class RestaurantViewSet(PlaceBaseViewSet):
    queryset = Restaurant.objects.all()
    serializer_class = RestaurantSerializer

    # 10.7 Thêm sửa xóa Menu/Món ăn
    @action(detail=True, methods=['post', 'put', 'delete'], url_path='menu')
    def manage_menu(self, request, business_id=None):
        instance = self.get_object()
        if instance.owner != request.user:
            return Response({"success": False, "message": "Bạn không phải chủ sở hữu, không quản lý được menu."}, status=status.HTTP_403_FORBIDDEN)
        
        
        if request.method == 'POST':
            dish = {
                "dish_id": str(uuid.uuid4()),
                "dish_name": request.data.get('dish_name'),
                "price": int(request.data.get('price', 0)),
                "description": request.data.get('description', '')
            }

            dishes = instance.dishes or []
            dishes.append(dish)

            instance.dishes = dishes
            instance.save()
            return Response({"success": True, "message": "Thêm món thành công", "dish": dish}, status=status.HTTP_200_OK)
            
            
        elif request.method == 'PUT':
            d_id = request.data.get('dish_id')
            for d in instance.dishes:
                if str(d.get("dish_id")) == str(d_id):
                    d["dish_name"] = request.data.get('dish_name', d.get("dish_name"))

                    if 'price' in request.data:
                        d["price"] = int(request.data.get('price'))

                    d["description"] = request.data.get('description', d.get("description"))

                    instance.dishes = instance.dishes
                    instance.save()

                    return Response({"success": True})
            return Response({"success": False, "message": "Không tìm thấy món ăn"}, status=status.HTTP_404_NOT_FOUND)
            

        elif request.method == 'DELETE':
            d_id = request.data.get('dish_id')
            instance.dishes = [
                d for d in instance.dishes
                if str(d.get("dish_id")) != str(d_id)
            ]

            instance.save()
            return Response({"success": True, "message": "Xóa món thành công"}, status=status.HTTP_200_OK)

class HotelViewSet(PlaceBaseViewSet):
    queryset = Hotel.objects.all()
    serializer_class = HotelSerializer

    # 10.8 Thêm sửa xóa danh sách phòng khách sạn
    @action(detail=True, methods=['post', 'put', 'delete'], url_path='rooms')
    def manage_rooms(self, request, business_id=None):
        instance = self.get_object()
        if instance.owner != request.user:
            return Response({"success": False, "message": "Bạn không phải chủ sở hữu, không thay đổi phòng được."}, status=status.HTTP_403_FORBIDDEN)
        

        # ===================== POST =====================
        if request.method == 'POST':
            try:
                room = {
                    "room_type_id": str(uuid.uuid4()),
                    "type_name": request.data.get('type_name'),
                    "price": int(request.data.get('price', 0)),
                    "description": request.data.get('description', '')
                }

                rooms = instance.room_types or []
                rooms.append(room)

                instance.room_types = rooms
                instance.save()

                return Response({
                    "success": True,
                    "message": "Thêm phòng thành công",
                    "room": room
                }, status=status.HTTP_200_OK)

            except Exception as e:
                return Response({
                    "success": False,
                    "message": str(e)
                }, status=status.HTTP_400_BAD_REQUEST)

        # ===================== PUT =====================
        elif request.method == 'PUT':
            r_id = request.data.get('room_type_id')

            if not r_id:
                return Response({
                    "success": False,
                    "message": "Thiếu room_type_id"
                }, status=status.HTTP_400_BAD_REQUEST)

            rooms = instance.room_types or []

            for r in rooms:
                if str(r.get("room_type_id")) == str(r_id):

                    r["type_name"] = request.data.get('type_name', r.get("type_name"))

                    if 'price' in request.data:
                        r["price"] = int(request.data.get('price'))

                    r["description"] = request.data.get('description', r.get("description"))

                    instance.room_types = rooms
                    instance.save()

                    return Response({
                        "success": True,
                        "message": "Sửa phòng thành công",
                        "room": r
                    }, status=status.HTTP_200_OK)

            return Response({
                "success": False,
                "message": "Không tìm thấy phòng khách sạn"
            }, status=status.HTTP_404_NOT_FOUND)

        # ===================== DELETE =====================
        elif request.method == 'DELETE':
            r_id = request.data.get('room_type_id')

            if not r_id:
                return Response({
                    "success": False,
                    "message": "Thiếu room_type_id"
                }, status=status.HTTP_400_BAD_REQUEST)

            rooms = instance.room_types or []

            new_rooms = [
                r for r in rooms
                if str(r.get("room_type_id")) != str(r_id)
            ]

            instance.room_types = new_rooms
            instance.save()

            return Response({
                "success": True,
                "message": "Xóa phòng thành công"
            }, status=status.HTTP_200_OK)

class AttractionViewSet(PlaceBaseViewSet):
    queryset = Attraction.objects.all()
    serializer_class = AttractionSerializer

    

# Mục 5, 6: Browse và Detail
# Khang đã hoàn thành cái hàm này, đã check thành công 
def map_id_fields(data_list):
    return [
        {
            "id": item.get("business_id"),
            **{k: v for k, v in item.items() if k != "business_id"}
        }
        for item in data_list
    ]
    
class PlaceBrowseView(APIView):
    """
    5: List địa điểm (trường hợp Lần đầu / Sau đó)
    """

    def get(self, request):
        try:
            filters = request.GET.dict()
            has_filters = any(k in ["travel_style", "food_type", "accommodation_type", "name"] for k in filters.keys())
            
            # Thêm cái này để search tên
            search_name = filters.get("name", "").strip()
            # print("fill: ", filters, "  Name: ",  search_name)
            # Cần trả về format {"Hotels": [...], "Restaurants": [...], "Attractions": [...]}
            # Các data chỉ gồm id, name, address, rating, price_level
            response_data = {}
            fields = ['business_id', 'name', 'address', 'rating', 'price_level']

            response_data = {}
            if not has_filters:
                # Lần đầu: Random 12 items
                # Không dùng "?" để lấy ngẫu nhiên vì nó lỗi
                h_data = list(Hotel.objects.all()[:50].values(*fields))
                r_data = list(Restaurant.objects.all()[:50].values(*fields))
                a_data = list(Attraction.objects.all()[:50].values(*fields))
                
                # Trộn ngẫu nhiên danh sách bằng Python (không lỗi DB)
                import random
                random.shuffle(h_data)
                random.shuffle(r_data)
                random.shuffle(a_data)

                response_data = {
                    "Hotels": map_id_fields(h_data[:12]),
                    "Restaurants": map_id_fields(r_data[:12]),
                    "Attractions": map_id_fields(a_data[:12]),
                }
            else:
                # Có filter: Mỗi lần chỉ lọc 1 loại
                if "accommodation_type" in filters:
                    h_qs = Hotel.objects.filter(hotel_type=filters["accommodation_type"]).values(*fields)
                    response_data = {"Hotels": map_id_fields(list(h_qs))}
                elif "food_type" in filters:
                    food_type = int(filters["food_type"])
                    r_qs = get_restaurants_by_food_type(food_type, fields)
                    response_data = {"Restaurants": map_id_fields(r_qs)}
                elif "travel_style" in filters:
                    travel_style = int(filters["travel_style"])
                    a_qs = get_attractions_by_travel_style(travel_style, fields)
                    response_data = {"Attractions": map_id_fields(a_qs)}
                elif search_name:
                    # Lọc gần đúng theo tên (không phân biệt hoa thường)
                    # Chúng ta tìm ở cả 3 danh mục
                    h_search = Hotel.objects.filter(name__icontains=search_name).values(*fields)
                    r_search = Restaurant.objects.filter(name__icontains=search_name).values(*fields)
                    a_search = Attraction.objects.filter(name__icontains=search_name).values(*fields)

                    response_data = {
                        "Hotels": map_id_fields(list(h_search)),
                        "Restaurants": map_id_fields(list(r_search)),
                        "Attractions": map_id_fields(list(a_search))
                    }

            # print("Dữ liệu trả về nè", response_data)
            return Response(response_data, status=status.HTTP_200_OK)
                
        # Cái đống này là để in lỗi chi tiết (nếu có) cho AI nó dễ tìm lỗi
        except Exception as e:
            print("--- DEBUG ERROR ---")
            traceback.print_exc() # Nó sẽ in chi tiết lỗi dòng nào, file nào ra Terminal
            print("-------------------")
            return Response({'success': False, 'message': str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


# Cái hàm này tạm thời bỏ
class PlaceDetailUniversalView(APIView):
    """
    6: Thông tin chi tiết
    Lấy ID truy xuất tự động và parse đúng dữ liệu
    """
    def get(self, request, place_id):
        try:
            # Detect collection
            if Restaurant.objects.filter(id=place_id).exists():
                serializer = RestaurantSerializer(Restaurant.objects.get(id=place_id))
            elif Hotel.objects.filter(id=place_id).exists():
                serializer = HotelSerializer(Hotel.objects.get(id=place_id))
            elif Attraction.objects.filter(id=place_id).exists():
                serializer = AttractionSerializer(Attraction.objects.get(id=place_id))
            else:
                return Response({"success": False, "message": "Không tìm thấy địa điểm"}, status=status.HTTP_404_NOT_FOUND)
                
            return Response({"success": True, "data": serializer.data}, status=status.HTTP_200_OK)
            
        except Exception as e:
            return Response({'success': False, 'message': str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
        