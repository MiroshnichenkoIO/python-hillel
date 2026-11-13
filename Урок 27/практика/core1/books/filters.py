import django_filters
from django.db.models import DecimalField, ExpressionWrapper, F
from .models import Book


class BookFilter(django_filters.FilterSet):
    title = django_filters.CharFilter(field_name='title', lookup_expr='icontains')
    author = django_filters.CharFilter(field_name='author', lookup_expr='icontains')
    min_price = django_filters.NumberFilter(field_name='price', lookup_expr='gte')
    max_price = django_filters.NumberFilter(field_name='price', lookup_expr='lte')
    min_discount = django_filters.NumberFilter(field_name='discount', lookup_expr='gte')
    max_discount = django_filters.NumberFilter(field_name='discount', lookup_expr='lte')
    has_discount = django_filters.BooleanFilter(method='filter_has_discount')
    min_final_price = django_filters.NumberFilter(method='filter_min_final_price')
    max_final_price = django_filters.NumberFilter(method='filter_max_final_price')

    class Meta:
        model = Book
        fields = {
            'author': ['exact'],
            'price': ['exact'],
            'category': ['exact'],
            'category__name': ['exact', 'icontains'],
            'published_date': ['gte', 'lte'],
        }

    @staticmethod
    def with_final_price(queryset):
        """Ціна зі знижкою."""
        return queryset.alias(
            final_price_db=ExpressionWrapper(
                F('price') * (100 - F('discount')) / 100,
                output_field=DecimalField(max_digits=10, decimal_places=2),
            )
        )

    def filter_has_discount(self, queryset, name, value):
        """Є знижка."""
        return queryset.filter(discount__gt=0) if value else queryset.filter(discount=0)

    def filter_min_final_price(self, queryset, name, value):
        """Від ціни."""
        return self.with_final_price(queryset).filter(final_price_db__gte=value)

    def filter_max_final_price(self, queryset, name, value):
        """До ціни."""
        return self.with_final_price(queryset).filter(final_price_db__lte=value)
