# charity_app/urls.py
from django.urls import path
from .views import (
    # 基础视图
    dashboard_views,

    # 受助者视图
    beneficiary_views,

    # 捐赠者视图
    donor_views,

    # 物资视图
    material_views,

    # 项目视图
    project_views,
)

urlpatterns = [
    # ============= 仪表板 =============
    path('', dashboard_views.dashboard_index, name='dashboard_index'),
    path('dashboard/', dashboard_views.dashboard_index, name='dashboard'),

    # ============= 受助者管理 =============
    path('beneficiaries/', beneficiary_views.beneficiary_list, name='beneficiary_list'),
    path('beneficiaries/create/', beneficiary_views.beneficiary_create, name='beneficiary_create'),
    path('beneficiaries/<int:beneficiary_id>/', beneficiary_views.beneficiary_detail, name='beneficiary_detail'),
    path('beneficiaries/<int:beneficiary_id>/update/', beneficiary_views.beneficiary_update, name='beneficiary_update'),
    path('beneficiaries/<int:beneficiary_id>/delete/', beneficiary_views.beneficiary_delete, name='beneficiary_delete'),
    path('beneficiaries/<int:beneficiary_id>/donation-source/', beneficiary_views.beneficiary_donation_source,
         name='beneficiary_donation_source'),



    # ============= 捐赠者管理 =============
    path('donors/', donor_views.donor_list, name='donor_list'),
    path('donors/create/', donor_views.donor_create, name='donor_create'),
    path('donors/<int:donor_id>/', donor_views.donor_detail, name='donor_detail'),
    path('donors/<int:donor_id>/update/', donor_views.donor_update, name='donor_update'),
    path('donors/<int:donor_id>/delete/', donor_views.donor_delete, name='donor_delete'),

    # 捐赠者捐赠功能
    path('donors/<int:donor_id>/donations/', donor_views.my_donations, name='my_donations'),
    path('donate/', donor_views.donate_material, name='donate_material'),
    path('donations/<int:donation_id>/flow/', donor_views.donation_flow, name='donation_flow'),

    # AJAX接口
    path('api/get_materials_for_project/<int:project_id>/', donor_views.get_materials_for_project,
         name='get_materials_by_project_id'),

    # ============= 物资管理 =============
    path('materials/', material_views.material_list, name='material_list'),
    path('materials/create/', material_views.material_create, name='material_create'),
    path('materials/<int:material_id>/', material_views.material_detail, name='material_detail'),
    path('materials/<int:material_id>/update/', material_views.material_update, name='material_update'),
    path('materials/<int:material_id>/delete/', material_views.material_delete, name='material_delete'),

    # 物资搜索
    path('materials/search/', material_views.material_search, name='material_search'),
    path('api/search-materials/', material_views.search_materials_ajax, name='search_materials_ajax'),

    # ============= 项目管理 =============
    path('projects/', project_views.project_list, name='project_list'),
    path('projects/create/', project_views.project_create, name='project_create'),
    path('projects/<int:project_id>/', project_views.project_detail, name='project_detail'),
    path('projects/<int:project_id>/update/', project_views.project_update, name='project_update'),
    path('projects/<int:project_id>/delete/', project_views.project_delete, name='project_delete'),

    # 项目物资管理
    path('projects/<int:project_id>/add-material/', project_views.add_project_material, name='project_add_material'),
    path('projects/<int:project_id>/change-status/', project_views.change_project_status, name='project_change_status'),

    # 项目发放管理
    path('projects/<int:project_id>/distribute/', project_views.distribute_material, name='project_distribute'),
    path('distributions/', project_views.distribution_history, name='all_distributions'),
    path('projects/<int:project_id>/distributions/', project_views.distribution_history, name='project_distributions'),
    path('projects/<int:project_id>/donations/', project_views.donation_history, name='project_donations'),
    path('distributions/<int:distribution_id>/flow/', project_views.distribution_flow, name='distribution_flow'),

    # AJAX接口
    path('api/projects/<int:project_id>/materials/', project_views.get_materials_by_project,
         name='get_project_materials'),
]

# 添加说明文档
"""
URL模式说明：

1. 基础URL结构：
   /beneficiaries/         - 受助者管理
   /donors/                - 捐赠者管理  
   /materials/             - 物资管理
   /projects/              - 项目管理

2. CRUD操作模式：
   - list:   /{model}/                    (GET)
   - create: /{model}/create/             (GET/POST)
   - detail: /{model}/<id>/              (GET)
   - update: /{model}/<id>/update/       (GET/POST)
   - delete: /{model}/<id>/delete/       (GET/POST)

3. 业务功能URL：
   - 捐赠: /donate/
   - 发放: /projects/<id>/distribute/
   - 流向查询: /donations/<id>/flow/, /distributions/<id>/flow/

4. AJAX接口：
   - 以 /api/ 开头
   - 返回JSON数据

5. 命名规范：
   - 视图函数名: {model}_{action} (如 donor_list)
   - URL名: {model}_{action} (如 donor_list)
   - 带参数的URL: {model}_{action} (如 donor_detail)
"""