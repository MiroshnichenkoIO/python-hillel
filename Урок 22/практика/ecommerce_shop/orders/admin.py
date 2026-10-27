from django.contrib import admin

from .models import Customer, Order, OrderItem


class OrderItemInline(admin.TabularInline):
    model = OrderItem
    raw_id_fields = ('product',)
    extra = 0


@admin.register(Customer)
class CustomerAdmin(admin.ModelAdmin):
    list_display = ('first_name', 'last_name', 'email', 'phone', 'city')
    search_fields = ('first_name', 'last_name', 'email', 'phone')


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = ('id', 'customer', 'status', 'paid', 'items', 'total')
    list_filter = ('customer', 'status', 'paid')
    inlines = [OrderItemInline]

    def get_queryset(self, request):
        return super().get_queryset(request).prefetch_related('items')

    @admin.display(description='Позицій')
    def items(self, obj: Order) -> int:
        return len(obj.items.all())

    @admin.display(description='Сума, грн')
    def total(self, obj: Order):
        return obj.get_global_cost()
