# charity_app/views/donor_views.py
# - donor_list()            # 显示捐赠者列表
# - donor_detail()          # 显示捐赠者详情（含捐赠历史）
# - donor_create()          # 创建捐赠者表单
# - donor_update()          # 更新捐赠者表单
# - donor_delete()          # 删除确认和执行
# - donate_material()       # 捐赠物资表单/执行
# - get_materials_for_project() # 获取项目的可捐赠物资列表（AJAX接口）
# - donation_flow()         # 查看捐赠流向详情
# - my_donations()          # 捐赠者的捐赠记录

from django.shortcuts import render, redirect, get_object_or_404
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.contrib import messages
from ..services.donor_service import DonorService
import json
import logging
logger = logging.getLogger(__name__)

# ============= 捐赠者管理 =============

def donor_list(request):
    """显示捐赠者列表"""
    service = DonorService()

    # 获取查询参数
    page = int(request.GET.get('page', 1))
    name = request.GET.get('name', '')
    anonymous = request.GET.get('anonymous', '')

    # 构建过滤条件
    filters = {}
    if name:
        filters['name'] = name
    if anonymous in ['true', 'false']:
        filters['anonymous'] = anonymous == 'true'

    # 获取捐赠者列表
    donors = service.list_donors(page=page, filters=filters)

    context = {
        'donors': donors,
        'name_filter': name,
        'anonymous_filter': anonymous,
        'current_page': page
    }
    return render(request, 'charity_app/donor/list.html', context)


def donor_detail(request, donor_id):
    """显示捐赠者详情"""
    service = DonorService()

    # 获取捐赠者信息
    donor = service.get_donor(donor_id)
    if not donor:
        return render(request, 'charity_app/404.html', status=404)

    # 获取捐赠历史
    page = int(request.GET.get('page', 1))
    donation_history = service.get_donor_donation_history(donor_id, page=page)

    # 获取捐赠统计
    donor_stats = service.get_donor_stats(donor_id)

    context = {
        'donor': donor,
        'donation_history': donation_history,
        'donor_stats': donor_stats or {},
        'current_page': page
    }
    return render(request, 'charity_app/donor/detail.html', context)


def donor_create(request):
    """创建捐赠者表单"""
    if request.method == 'POST':
        service = DonorService()

        try:
            # 获取表单数据
            donor_data = {
                'donor_name': request.POST.get('donor_name'),
                'donor_contact': request.POST.get('donor_contact', ''),
                'is_anonymous': request.POST.get('is_anonymous') == 'true'
            }

            # 验证必需字段
            if not donor_data['donor_name']:
                messages.error(request, '捐赠者姓名不能为空')
                return render(request, 'charity_app/donor/create.html', {'form_data': donor_data})

            # 创建捐赠者
            donor_id = service.create_donor(donor_data)

            messages.success(request, '捐赠者创建成功')
            return redirect('donor_detail', donor_id=donor_id)

        except Exception as e:
            messages.error(request, f'创建失败: {str(e)}')
            return render(request, 'charity_app/donor/create.html', {'form_data': request.POST.dict()})

    # GET请求显示表单
    return render(request, 'charity_app/donor/create.html')


def donor_update(request, donor_id):
    """更新捐赠者表单"""
    service = DonorService()

    # 获取捐赠者信息
    donor = service.get_donor(donor_id)
    if not donor:
        return render(request, 'charity_app/404.html', status=404)

    if request.method == 'POST':
        try:
            # 获取更新数据
            update_data = {
                'donor_name': request.POST.get('donor_name'),
                'donor_contact': request.POST.get('donor_contact', ''),
                'is_anonymous': request.POST.get('is_anonymous') == 'true'
            }

            # 验证必需字段
            if not update_data['donor_name']:
                messages.error(request, '捐赠者姓名不能为空')
                return render(request, 'charity_app/donor/update.html', {
                    'donor': donor,
                    'form_data': update_data
                })

            # 更新捐赠者
            service.update_donor(donor_id, update_data)

            messages.success(request, '捐赠者信息更新成功')
            return redirect('donor_detail', donor_id=donor_id)

        except Exception as e:
            messages.error(request, f'更新失败: {str(e)}')
            return render(request, 'charity_app/donor/update.html', {
                'donor': donor,
                'form_data': request.POST.dict()
            })

    # GET请求显示表单
    return render(request, 'charity_app/donor/update.html', {'donor': donor})


@csrf_exempt
def donor_delete(request, donor_id):
    """删除捐赠者"""
    service = DonorService()

    # 获取捐赠者信息
    donor = service.get_donor(donor_id)
    if not donor:
        return render(request, 'charity_app/404.html', status=404)

    if request.method == 'POST':
        try:
            # 删除捐赠者
            success = service.delete_donor(donor_id)

            if success:
                messages.success(request, '捐赠者删除成功')
                return redirect('donor_list')
            else:
                messages.error(request, '删除失败')
                return redirect('donor_detail', donor_id=donor_id)

        except ValueError as e:
            messages.error(request, str(e))
            return redirect('donor_detail', donor_id=donor_id)
        except Exception as e:
            messages.error(request, f'删除失败: {str(e)}')
            return redirect('donor_detail', donor_id=donor_id)

    # GET请求显示确认页面
    return render(request, 'charity_app/donor/delete.html', {'donor': donor})


# ============= 捐赠功能 =============

def donate_material(request):
    """捐赠物资表单/执行"""
    service = DonorService()

    if request.method == 'GET':
        # 获取活跃项目和物资列表
        projects = service.get_active_projects()

        # 获取URL参数中的项目ID
        url_project_id = request.GET.get('project_id')
        selected_project_id = None

        # 如果有URL参数，验证是否存在
        if url_project_id and url_project_id.isdigit():
            project_id_int = int(url_project_id)
            # 检查项目是否存在
            for project in projects:
                if project.get('project_id') == project_id_int:
                    selected_project_id = project_id_int
                    break

        # 如果没有指定或无效，使用第一个项目
        if not selected_project_id and projects:
            selected_project_id = projects[0].get('project_id')

        # 转换为字符串用于模板
        selected_project_id_str = str(selected_project_id) if selected_project_id else ''

        context = {
            'projects': projects,
            'selected_project_id': selected_project_id_str,
        }
        return render(request, 'charity_app/donor/donate.html', context)
    elif request.method == 'POST':
        try:
            # 获取捐赠数据
            donor_id = request.POST.get('donor_id')
            project_id = request.POST.get('project_id')
            material_id = request.POST.get('material_id')
            quantity = request.POST.get('quantity')
            batch_number = request.POST.get('batch_number', '')

            # 验证必需字段
            required_fields = ['donor_id', 'project_id', 'material_id', 'quantity']
            for field in required_fields:
                if not locals()[field]:
                    messages.error(request, f'{field.replace("_", " ")}不能为空')
                    return redirect('donate_material')

            # 执行捐赠
            result = service.donate_to_project(
                donor_id=int(donor_id),
                project_id=int(project_id),
                material_id=int(material_id),
                quantity=float(quantity),
                batch_number=batch_number if batch_number else None
            )

            if result['success']:
                messages.success(request, result['message'])
                return redirect('donation_flow', donation_id=result['donation_id'])
            else:
                messages.error(request, result['error'])
                return redirect('donate_material')

        except (ValueError, TypeError) as e:
            messages.error(request, '数据格式错误')
            return redirect('donate_material')
        except Exception as e:
            messages.error(request, f'捐赠失败: {str(e)}')
            return redirect('donate_material')


@csrf_exempt
def get_materials_for_project(request, project_id):
    """获取项目的可捐赠物资列表（AJAX接口）"""
    if request.method == 'GET':
        try:
            logger.info(f"获取项目 {project_id} 的可用物资")

            # 项目ID已经从路径参数中获取，不需要再从GET参数获取
            service = DonorService()
            materials = service.get_available_materials(project_id)  # project_id已经是整数

            # 确保返回的数据结构正确
            if not isinstance(materials, list):
                materials = []

            # 格式化返回数据，确保字段名正确
            formatted_materials = []
            for material in materials:
                formatted_materials.append({
                    'id': material.get('material_id') or material.get('id'),
                    'material_id': material.get('material_id') or material.get('id'),
                    'material_name': material.get('material_name') or material.get('name', '未知物资'),
                    'unit': material.get('unit', '个'),
                    'current_inventory': material.get('stock_quantity') or material.get('current_inventory') or 0,
                    'stock_quantity': material.get('stock_quantity') or material.get('current_inventory') or 0,
                    'description': material.get('description', ''),
                    'category': material.get('category', '未分类'),
                    'target_quantity': material.get('target_quantity', 0),
                    'completion_percent': material.get('completion_percent', 0)
                })

            logger.info(f"项目 {project_id} 找到 {len(formatted_materials)} 个可用物资")

            return JsonResponse({
                'success': True,
                'project_id': project_id,
                'materials': formatted_materials,
                'count': len(formatted_materials)
            })

        except Exception as e:
            logger.error(f"获取物资列表失败: {e}", exc_info=True)
            return JsonResponse({
                'success': False,
                'message': f'获取物资列表失败: {str(e)}'
            }, status=500)

    return JsonResponse({
        'success': False,
        'message': '方法不允许'
    }, status=405)


def donation_flow(request, donation_id):
    """查看捐赠流向详情"""
    service = DonorService()

    try:
        flow_info = service.get_donation_flow(donation_id)

        if not flow_info['success']:
            messages.error(request, flow_info['error'])
            return redirect('donor_list')

        # 计算已发放总量 - 使用 linked_quantity
        distribution_flow = flow_info['distribution_flow']
        total_distributed = sum(flow.get('linked_quantity', 0) for flow in distribution_flow)

        context = {
            'donation_info': flow_info['donation_info'],
            'distribution_flow': distribution_flow,
            'has_flow': len(distribution_flow) > 0,
            'total_distributed': total_distributed  # 已发放总量
        }
        return render(request, 'charity_app/donor/donation_flow.html', context)

    except Exception as e:
        messages.error(request, f'加载捐赠流向失败: {str(e)}')
        return redirect('donor_list')


def my_donations(request, donor_id):
    """捐赠者的捐赠记录"""
    service = DonorService()

    # 验证捐赠者存在
    donor = service.get_donor(donor_id)
    if not donor:
        return render(request, 'charity_app/404.html', status=404)

    # 获取捐赠历史
    page = int(request.GET.get('page', 1))
    donation_history = service.get_donor_donation_history(donor_id, page=page)

    # 获取捐赠统计
    donor_stats = service.get_donor_stats(donor_id)

    context = {
        'donor': donor,
        'donation_history': donation_history,
        'donor_stats': donor_stats or {},
        'current_page': page
    }
    return render(request, 'charity_app/donor/my_donations.html', context)
