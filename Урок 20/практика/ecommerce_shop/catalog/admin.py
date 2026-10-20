from django.contrib import admin

from .models import Category, Product


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ('name', 'slug', 'parent')
    prepopulated_fields = {'slug': ('name',)}


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = ('name', 'sku', 'price', 'stock', 'is_active', 'created_at', 'category')
    list_editable = ('price', 'stock', 'is_active')
    list_filter = ('is_active', 'created_at', 'category')
    prepopulated_fields = {'slug': ('name',)}
