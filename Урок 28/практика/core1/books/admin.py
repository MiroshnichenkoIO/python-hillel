from django.contrib import admin
from .models import Book, Category, Review


@admin.register(Book)
class BookAdmin(admin.ModelAdmin):
    list_display = ('title', 'author', 'owner', 'category', 'price', 'published_date', 'created_at')
    search_fields = ('title', 'author')
    list_filter = ('published_date', 'category')


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ('name', 'description')
    search_fields = ('name',)


@admin.register(Review)
class ReviewAdmin(admin.ModelAdmin):
    list_display = ('book', 'author_name', 'rating', 'created_at')
    list_filter = ('rating',)
