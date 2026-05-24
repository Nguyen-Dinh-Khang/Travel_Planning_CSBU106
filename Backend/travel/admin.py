from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from .models import User, Location, Attraction, Hotel, Restaurant, TravelOutput, TravelInput
import json
from django.utils.html import format_html



# --- Cấu hình cho Model User ---
@admin.register(User)
class UserAdmin(BaseUserAdmin):
    # Hiển thị danh sách ở trang chủ Admin
    list_display = ('id', 'email', 'username', 'role')
    
    # Cho phép tìm kiếm nhanh
    search_fields = ('email', 'username', 'role')
    
    # Phân nhóm thông tin khi bấm vào xem chi tiết User
    fieldsets = BaseUserAdmin.fieldsets + (
        ('Thông tin bổ sung', {'fields': ('role', 'type_location')}),
    )
    
    # Cho phép thêm các trường này khi tạo User mới trong Admin
    add_fieldsets = BaseUserAdmin.add_fieldsets + (
        ('Thông tin bổ sung', {'fields': ('role', 'type_location')}),
    )


class ReadOnlyAdmin(admin.ModelAdmin):
    """
    Lớp base giúp biến các model thành chế độ: Xem & Xóa.
    Triệt tiêu hoàn toàn khả năng chỉnh sửa để tránh lỗi dữ liệu phức tạp.
    """
    def has_add_permission(self, request):
        return False  # Không cho thêm mới tại Admin

    def has_change_permission(self, request, obj=None):
        return False  # Không cho sửa (Nút Save sẽ biến mất)

    def has_delete_permission(self, request, obj=None):
        return True   # Vẫn giữ lại quyền Xóa

    # Tự động biến mọi trường thành readonly để hiển thị dữ liệu
    def get_readonly_fields(self, request, obj=None):
        # Tự động lấy tất cả các trường trong Database để hiển thị
        return [field.name for field in self.model._meta.fields]

# --- Đăng ký các Model ---

@admin.register(Location)
class LocationAdmin(ReadOnlyAdmin):
    # Hiển thị ID và các trường của mốc địa chỉ
    list_display = ('id', 'name', 'is_city') # Thay bằng field thực tế bạn có
    # Tự động hiển thị toàn bộ fields nhờ ReadOnlyAdmin

@admin.register(Attraction)
class AttractionAdmin(ReadOnlyAdmin):
    list_display = ('id', 'name', 'tags', 'rating')
    search_fields = ('name', 'owner__username')

@admin.register(Hotel)
class HotelAdmin(ReadOnlyAdmin):
    list_display = ('id', 'name', 'hotel_type', 'rating')
    search_fields = ('name', 'owner__username')

@admin.register(Restaurant)
class RestaurantAdmin(ReadOnlyAdmin):
    list_display = ('id', 'name', 'price_level', 'rating')
    search_fields = ('name', 'owner__username')

@admin.register(TravelOutput)
class TravelOutputAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "user",
        "input_id",
        "created_at",
        "get_days_count",
    )

    search_fields = ("input_id", "user__username")
    list_filter = ("created_at",)
    ordering = ("-created_at",)

    readonly_fields = ("created_at", "formatted_summary", "formatted_itinerary")

    fieldsets = (
        ("Thông tin cơ bản", {
            "fields": ("user", "input_id", "created_at")
        }),
        ("Thông tin tổng kết", {
            "fields": ("formatted_summary",)
        }),
        ("Lịch trình chi tiết", {
            "fields": ("formatted_itinerary",)
        }),
    )

    # 👉 Hiển thị số ngày
    def get_days_count(self, obj):
        return len(obj.itinerary) if obj.itinerary else 0
    get_days_count.short_description = "Số ngày"

    # 👉 Format JSON cho dễ đọc
    def formatted_summary(self, obj):
        return format_html(
            "<pre style='white-space: pre-wrap'>{}</pre>",
            json.dumps(obj.summary_info, indent=2, ensure_ascii=False)
        )
    formatted_summary.short_description = "Summary Info"

    def formatted_itinerary(self, obj):
        return format_html(
            "<pre style='white-space: pre-wrap'>{}</pre>",
            json.dumps(obj.itinerary, indent=2, ensure_ascii=False)
        )
    formatted_itinerary.short_description = "Itinerary"

@admin.register(TravelInput)
class TravelInputAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "area",
        "num_people",
        "budget",
        "departure_date",
        "return_date",
        "get_days",
        "get_total_percentage",
    )

    search_fields = ("area",)
    list_filter = ("area", "departure_date", "return_date")
    ordering = ("-departure_date",)

    readonly_fields = (
        "formatted_travel_style",
        "formatted_food_type",
        "formatted_accommodation_type",
    )

    fieldsets = (
        ("Thông tin cơ bản", {
            "fields": (
                "area",
                "num_people",
                "budget",
                "departure_date",
                "return_date",
            )
        }),
        ("Phân bổ ngân sách (%)", {
            "fields": (
                "percentage_hotel",
                "percentage_restaurant",
                "percentage_attraction",
            )
        }),
        ("Tùy chọn thêm", {
            "fields": (
                "location",
                "formatted_travel_style",
                "formatted_food_type",
                "formatted_accommodation_type",
            )
        }),
    )

    # 👉 Tính số ngày
    def get_days(self, obj):
        if obj.departure_date and obj.return_date:
            return (obj.return_date - obj.departure_date).days + 1
        return 0
    get_days.short_description = "Số ngày"

    # 👉 Tổng % (debug rất hữu ích)
    def get_total_percentage(self, obj):
        return (
            (obj.percentage_hotel or 0) +
            (obj.percentage_restaurant or 0) +
            (obj.percentage_attraction or 0)
        )
    get_total_percentage.short_description = "Tổng %"

    # 👉 Format JSON
    def pretty_json(self, data):
        return format_html(
            "<pre style='white-space: pre-wrap'>{}</pre>",
            json.dumps(data, indent=2, ensure_ascii=False)
        )

    def formatted_travel_style(self, obj):
        return self.pretty_json(obj.travel_style)
    formatted_travel_style.short_description = "Travel Style"

    def formatted_food_type(self, obj):
        return self.pretty_json(obj.food_type)
    formatted_food_type.short_description = "Food Type"

    def formatted_accommodation_type(self, obj):
        return self.pretty_json(obj.accommodation_type)
    formatted_accommodation_type.short_description = "Accommodation Type"


