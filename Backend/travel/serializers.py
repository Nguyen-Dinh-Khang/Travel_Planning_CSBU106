from rest_framework import serializers
from .models import User, Restaurant, Hotel, Attraction, Location, TravelInput, TravelOutput, Dish, RoomTypePrice, Discount, Comment


# --- Dish Serializer ------------------------------------------------------------------
class DishSerializer(serializers.Serializer):
    dish_id = serializers.UUIDField(required=False)
    dish_name = serializers.CharField(max_length=100)
    price = serializers.IntegerField()
    description = serializers.CharField(required=False, allow_blank=True, allow_null=True)

# --- RoomTypePrice Serializer ---------------------------------------------------------
class RoomTypePriceSerializer(serializers.Serializer):
    room_type_id = serializers.UUIDField(required=False)
    type_name = serializers.CharField(max_length=100)
    price = serializers.IntegerField()
    description = serializers.CharField(required=False, allow_blank=True, allow_null=True)

# --- Discount Serializer --------------------------------------------------------------
class DiscountSerializer(serializers.Serializer):
    discount_id = serializers.UUIDField(required=False)
    title = serializers.CharField(max_length=200)
    percent = serializers.IntegerField()
    description = serializers.CharField(required=False, allow_blank=True, allow_null=True)
    start_date = serializers.DateField(required=False, allow_null=True)
    end_date = serializers.DateField(required=False, allow_null=True)

# --- Comment Serializer ---------------------------------------------------------------
class CommentSerializer(serializers.Serializer):
    comment_id = serializers.UUIDField(required=False)
    user_id = serializers.CharField(max_length=50, required=False, allow_blank=True, allow_null=True)
    commenter = serializers.CharField(max_length=100)
    content = serializers.CharField()
    date = serializers.DateTimeField(required=False, allow_null=True)

class RestaurantSerializer(serializers.ModelSerializer):
    dishes = DishSerializer(many=True, read_only=True)
    discounts = DiscountSerializer(many=True, read_only=True)
    comments = CommentSerializer(many=True, read_only=True)

    class Meta:
        model = Restaurant
        fields = '__all__'

class HotelSerializer(serializers.ModelSerializer):
    room_types = RoomTypePriceSerializer(many=True, read_only=True)
    discounts = DiscountSerializer(many=True, read_only=True)
    comments = CommentSerializer(many=True, read_only=True)

    class Meta:
        model = Hotel
        fields = '__all__'

class AttractionSerializer(serializers.ModelSerializer):
    discounts = DiscountSerializer(many=True, read_only=True)
    comments = CommentSerializer(many=True, read_only=True)

    class Meta:
        model = Attraction
        fields = '__all__'

class UserSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ['id', 'email', 'username', 'password', 'role', 'type_location']
        extra_kwargs = {
            'password': {'write_only': True},
            'role': {'read_only': True},
            'type_location': {'read_only': True}
        }

    def validate_email(self, value):
        value = value.strip().lower()
        # Lấy danh sách user trùng tên nhưng KHÔNG PHẢI là chính mình (trường hợp update)
        qs = User.objects.filter(email=value)
        
        if self.instance: # Nếu đang là Update
            qs = qs.exclude(pk=self.instance.pk)
            
        if qs.exists():
            raise serializers.ValidationError("Email đã tồn tại")
        return value

    def validate_username(self, value):
        value = value.strip()
        # Lấy danh sách user trùng tên nhưng KHÔNG PHẢI là chính mình (trường hợp update)
        qs = User.objects.filter(username=value)
        
        if self.instance: # Nếu đang là Update
            qs = qs.exclude(pk=self.instance.pk)
            
        if qs.exists():
            raise serializers.ValidationError("Username đã tồn tại")
        return value
        
    def validate_password(self, value):
        if len(value) < 6:
            raise serializers.ValidationError("Password quá ngắn")
        return value

    def create(self, validated_data):
        # 1. Mặc định luôn là USER để an toàn
        role = 'USER'
        type_location = 'NONE'
        
        # 2. Lấy request từ context (DRF tự động truyền request vào context khi gọi từ View)
        request = self.context.get('request')
        
        # 3. Kiểm tra: Nếu có người dùng đang đăng nhập VÀ người đó là ADMIN
        # (Lưu ý: user.role == 'ADMIN' dựa trên Model User bạn đã định nghĩa)
        if request and request.user.is_authenticated and getattr(request.user, 'role', None) == 'ADMIN':
            # Chỉ lúc này mới cho phép lấy role từ dữ liệu gửi lên (nếu có)
            role = validated_data.get('role', 'USER')
            type_location = validated_data.get('type_location', 'NONE')

        # 4. Tạo User với role đã được "thẩm định"   
        user = User(
            email=validated_data['email'],
            username=validated_data['username'],
            role=role,
            type_location=type_location
        )
        user.set_password(validated_data['password'])  # 🔥 cực kỳ quan trọng
        user.save()
        return user

    def update(self, instance, validated_data):
        password = validated_data.pop('password', None)

        # 1. Update các field bình thường
        for attr, value in validated_data.items():
            setattr(instance, attr, value)

        # 2. Nếu có password → validate + hash
        if password:
            if len(password) < 6:
                raise serializers.ValidationError("Password quá ngắn")
            instance.set_password(password)

        instance.save()
        return instance
    
class LocationSerializer(serializers.ModelSerializer):
    class Meta:
        model = Location
        fields = '__all__'

class TravelInputSerializer(serializers.ModelSerializer):
    class Meta:
        model = TravelInput
        fields = '__all__'

class TravelOutputSerializer(serializers.ModelSerializer):
    # field từ request (không có trong model)
    budget_breakdown = serializers.JSONField(write_only=True, required=False)
    schedule = serializers.JSONField(write_only=True)

    # field trả về (map ngược lại cho frontend)
    schedule_output = serializers.SerializerMethodField(read_only=True)
    budget_output = serializers.SerializerMethodField(read_only=True)

    class Meta:
        model = TravelOutput
        fields = '__all__'
        read_only_fields = ['user']

    # ================= VALIDATION =================
    def validate(self, attrs):
        errors = {}

        # input_id
        if not attrs.get('input_id'):
            errors['input_id'] = 'Trường này là bắt buộc.'

        # schedule
        schedule = attrs.get('schedule')
        if schedule is None:
            errors['schedule'] = 'schedule là bắt buộc.'
        elif not isinstance(schedule, list):
            errors['schedule'] = 'schedule phải là một list.'
        elif len(schedule) == 0:
            errors['schedule'] = 'schedule không được rỗng.'

        # summary_info
        summary = attrs.get('summary_info')
        if summary is None:
            errors['summary_info'] = 'summary_info là bắt buộc.'
        elif not isinstance(summary, dict):
            errors['summary_info'] = 'summary_info phải là object.'

        # budget_breakdown
        budget = attrs.get('budget_breakdown')
        if budget is not None and not isinstance(budget, dict):
            errors['budget_breakdown'] = 'budget_breakdown phải là object.'

        if errors:
            print("Lỗi validate nè: ", errors)
            raise serializers.ValidationError(errors)

        return attrs

    # ================= CREATE =================
    def create(self, validated_data):
        # lấy data custom
        budget = validated_data.pop('budget_breakdown', {})
        schedule = validated_data.pop('schedule', [])

        # đảm bảo summary luôn là dict
        raw_summary = validated_data.get('summary_info') or {}

        # merge budget và summary_info vào summary
        summary = {
            "summary_info": {
                "hotel": raw_summary.get("hotel"),
                "main_location": raw_summary.get("main_location"),
            },
            "budget_breakdown": budget
        }
        # Sau khi lấy dữ liệu ra đổi tên rồi đặt lại vào
        validated_data['summary_info'] = summary
        validated_data['itinerary'] = schedule

        # gắn user từ context
        request = self.context.get('request')
        if request and request.user:
            validated_data['user'] = request.user
        else:
            print("Lỗi Không xác định được người dùng")
            raise serializers.ValidationError({
                "user": "Không xác định được người dùng."
            })

        return super().create(validated_data)

    # ================= UPDATE =================
    def update(self, instance, validated_data):
        # lấy data custom
        budget = validated_data.pop('budget_breakdown', None)
        schedule = validated_data.pop('schedule', None)

        # lấy summary cũ từ DB
        old_summary = instance.summary_info or {}

        # lấy phần summary_info bên trong (nested)
        old_info = old_summary.get("summary_info", {})

        # lấy summary mới từ client (nếu có)
        incoming_summary = validated_data.pop('summary_info', {})
        
        # build lại summary_info con (giống create)
        new_info = {
            "hotel": incoming_summary.get("hotel", old_info.get("hotel")),
            "main_location": incoming_summary.get("main_location", old_info.get("main_location")),
        }

        # build lại toàn bộ summary (QUAN TRỌNG)
        summary = {
            "summary_info": new_info,
            "budget_breakdown": budget if budget is not None else old_summary.get("budget_breakdown")
        }

        # set lại
        validated_data['summary_info'] = summary

        # xử lý itinerary
        if schedule is not None:
            validated_data['itinerary'] = schedule

        return super().update(instance, validated_data)

    # ================= OUTPUT MAPPING =================
    def get_schedule_output(self, obj):
        return obj.itinerary

    def get_budget_output(self, obj):
        return obj.summary_info.get('budget_breakdown', {})