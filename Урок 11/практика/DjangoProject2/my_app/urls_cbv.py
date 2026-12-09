from django.urls import path

from .views_cbv import (
    CourseCreateView,
    CourseDeleteView,
    CourseListView,
    CourseUpdateView,
    FeedbackView,
    IndexView,
    InfoView,
    OrdersReportView,
    ProductCreateView,
    ProductListView,
    ReserveView,
    StocksView,
    WatchView,
)

urlpatterns = [
    path('', IndexView.as_view(), name='cbv_index'),
    path('info/', InfoView.as_view(), name='cbv_info'),
    path('watch/', WatchView.as_view(), name='cbv_watch'),
    path('stocks/', StocksView.as_view(), name='cbv_stocks'),
    path('reserve/', ReserveView.as_view(), name='cbv_reserve'),
    path('orders/', OrdersReportView.as_view(), name='cbv_orders'),
    path('products/', ProductListView.as_view(), name='cbv_product_list'),
    path('products/add/', ProductCreateView.as_view(), name='cbv_product_create'),
    path('courses/', CourseListView.as_view(), name='cbv_course_list'),
    path('courses/add/', CourseCreateView.as_view(), name='cbv_course_create'),
    path('courses/<int:pk>/edit/', CourseUpdateView.as_view(), name='cbv_course_edit'),
    path('courses/<int:pk>/delete/', CourseDeleteView.as_view(), name='cbv_course_delete'),
    path('feedback/', FeedbackView.as_view(), name='cbv_feedback'),
]
