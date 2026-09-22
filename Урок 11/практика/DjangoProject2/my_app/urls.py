from django.urls import path

from .views import (
    course_create_view,
    course_delete_view,
    course_edit_view,
    course_list_view,
    feedback_view,
    index_view,
    info_view,
    orders_report_view,
    product_create_view,
    product_list_view,
    reserve_view,
    stocks_view,
    watch_view,
)

urlpatterns = [
    path('', index_view, name='index_view'),
    path('info/', info_view, name='info_view'),
    path('watch/', watch_view, name='watch_view'),
    path('stocks/', stocks_view, name='stocks_view'),
    path('reserve/', reserve_view, name='reserve_view'),
    path('orders/', orders_report_view, name='orders_report_view'),
    path('products/', product_list_view, name='product_list_view'),
    path('products/add/', product_create_view, name='product_create_view'),
    path('courses/', course_list_view, name='course_list_view'),
    path('courses/add/', course_create_view, name='course_create_view'),
    path('courses/<int:pk>/edit/', course_edit_view, name='course_edit_view'),
    path('courses/<int:pk>/delete/', course_delete_view, name='course_delete_view'),
    path('feedback/', feedback_view, name='feedback_view'),
]
