# charity_app/views/project_views.py
# - project_list()          # 显示项目列表
# - project_detail()        # 显示项目详情
# - project_create()        # 创建项目表单
# - project_update()        # 更新项目表单
# - project_delete()        # 删除确认和执行
# - add_project_material()  # 向项目中添加物资
# - change_project_status() # 修改项目状态为募捐中
# - distribution_history()  # 发放记录
# - donation_history()      # 捐赠记录
# - distribute_material()   # 向受助者发放物资
# - distribution_flow()    # 发放物资追溯
# - get_materials_by_project() # 根据项目获取可发放的物资列表（AJAX接口）
from django.shortcuts import render, redirect
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.contrib import messages
from ..services.project_service import ProjectService
from ..services.material_service import MaterialService
from ..services.beneficiary_service import BeneficiaryService


def project_list(request):
    """显示项目列表"""
    service = ProjectService()

    # 获取查询参数
    page = int(request.GET.get('page', 1))
    name = request.GET.get('name', '')
    status = request.GET.get('status', '')

    # 构建过滤条件
    filters = {}
    if name:
        filters['name'] = name
    if status:
        filters['status'] = status

    # 获取项目列表
    projects = service.list_projects(page=page, filters=filters)

    # 状态选项
    status_options = ['未开始', '募捐中', '发放中', '已结束']

    context = {
        'projects': projects,
        'name_filter': name,
        'status_filter': status,
        'status_options': status_options,
        'current_page': page
    }
    return render(request, 'charity_app/project/list.html', context)


def project_detail(request, project_id):
    """显示项目详情"""
    service = ProjectService()

    # 获取项目信息
    project = service.get_project(project_id)
    if not project:
        return render(request, 'charity_app/404.html', status=404)

    # 获取项目统计信息
    project_stats = service.get_project_stats(project_id)

    # 获取项目库存
    project_stock = service.get_project_stock(project_id)

    # 获取项目物资配置
    project_materials = service.get_project_materials(project_id)

    context = {
        'project': project,
        'project_stats': project_stats or {},
        'project_stock': project_stock,
        'project_materials': project_materials,
        'has_stock': len(project_stock) > 0,
        'has_materials': len(project_materials) > 0
    }
    return render(request, 'charity_app/project/detail.html', context)


def project_create(request):
    """创建项目表单"""
    if request.method == 'POST':
        service = ProjectService()

        try:
            # 获取表单数据
            project_data = {
                'project_name': request.POST.get('project_name'),
                'project_description': request.POST.get('project_description', ''),
                'project_status': request.POST.get('project_status', '未开始')
            }

            # 验证必需字段
            if not project_data['project_name']:
                messages.error(request, '项目名称不能为空')
                return render(request, 'charity_app/project/create.html',
                              {'form_data': project_data})

            # 创建项目
            project_id = service.create_project(project_data)

            messages.success(request, '项目创建成功')
            return redirect('project_detail', project_id=project_id)

        except Exception as e:
            error_msg = str(e)
            if 'Duplicate entry' in error_msg or 'UNIQUE' in error_msg.upper():
                messages.error(request, '项目名称已存在')
            else:
                messages.error(request, f'创建失败: {error_msg}')
            return render(request, 'charity_app/project/create.html',
                          {'form_data': request.POST.dict()})

    # GET请求显示表单
    status_options = ['未开始', '募捐中', '发放中', '已结束']
    return render(request, 'charity_app/project/create.html',
                  {'status_options': status_options})


def project_update(request, project_id):
    """更新项目表单"""
    service = ProjectService()

    # 获取项目信息
    project = service.get_project(project_id)
    if not project:
        return render(request, 'charity_app/404.html', status=404)

    if request.method == 'POST':
        try:
            # 获取更新数据
            update_data = {
                'project_name': request.POST.get('project_name'),
                'project_description': request.POST.get('project_description', ''),
                'project_status': request.POST.get('project_status', project['project_status'])
            }

            # 验证必需字段
            if not update_data['project_name']:
                messages.error(request, '项目名称不能为空')
                return render(request, 'charity_app/project/update.html', {
                    'project': project,
                    'status_options': ['未开始', '募捐中', '发放中', '已结束'],
                    'form_data': update_data
                })

            # 更新项目
            success = service.update_project(project_id, update_data)

            if success:
                messages.success(request, '项目信息更新成功')
            else:
                messages.warning(request, '没有更新任何信息')

            return redirect('project_detail', project_id=project_id)

        except Exception as e:
            error_msg = str(e)
            if 'Duplicate entry' in error_msg or 'UNIQUE' in error_msg.upper():
                messages.error(request, '项目名称已存在')
            else:
                messages.error(request, f'更新失败: {error_msg}')
            return render(request, 'charity_app/project/update.html', {
                'project': project,
                'status_options': ['未开始', '募捐中', '发放中', '已结束'],
                'form_data': request.POST.dict()
            })

    # GET请求显示表单
    status_options = ['未开始', '募捐中', '发放中', '已结束']
    return render(request, 'charity_app/project/update.html', {
        'project': project,
        'status_options': status_options
    })


@csrf_exempt
def project_delete(request, project_id):
    """删除确认和执行"""
    service = ProjectService()

    # 获取项目信息
    project = service.get_project(project_id)
    if not project:
        return render(request, 'charity_app/404.html', status=404)

    if request.method == 'POST':
        try:
            # 删除项目
            success = service.delete_project(project_id)

            if success:
                messages.success(request, '项目删除成功')
                return redirect('project_list')
            else:
                messages.error(request, '删除失败')
                return redirect('project_detail', project_id=project_id)

        except ValueError as e:
            messages.error(request, str(e))
            return redirect('project_detail', project_id=project_id)
        except Exception as e:
            messages.error(request, f'删除失败: {str(e)}')
            return redirect('project_detail', project_id=project_id)

    # GET请求显示确认页面
    return render(request, 'charity_app/project/delete.html', {'project': project})


def add_project_material(request, project_id):
    """向项目中添加物资"""
    project_service = ProjectService()
    material_service = MaterialService()

    # 验证项目存在
    project = project_service.get_project(project_id)
    if not project:
        return render(request, 'charity_app/404.html', status=404)

    if request.method == 'POST':
        try:
            material_id = request.POST.get('material_id')
            target_quantity = request.POST.get('target_quantity')

            # 验证必需字段
            if not material_id:
                messages.error(request, '请选择物资')
                return redirect('project_add_material', project_id=project_id)

            if not target_quantity or float(target_quantity) <= 0:
                messages.error(request, '目标数量必须大于0')
                return redirect('project_add_material', project_id=project_id)

            # 添加物资到项目
            success = project_service.add_material(project_id, int(material_id), float(target_quantity))

            if success:
                messages.success(request, '物资添加成功')
            else:
                messages.error(request, '物资添加失败')

            return redirect('project_detail', project_id=project_id)

        except ValueError as e:
            messages.error(request, str(e))
            return redirect('project_add_material', project_id=project_id)
        except Exception as e:
            messages.error(request, f'添加失败: {str(e)}')
            return redirect('project_add_material', project_id=project_id)

    # GET请求显示表单
    # 获取所有物资（排除已添加的）
    all_materials = material_service.list_materials(page=1, page_size=100)
    existing_materials = project_service.get_project_materials(project_id)
    existing_material_ids = [m['material_id'] for m in existing_materials]

    available_materials = [m for m in all_materials if m['material_id'] not in existing_material_ids]

    context = {
        'project': project,
        'available_materials': available_materials,
        'has_materials': len(available_materials) > 0
    }
    return render(request, 'charity_app/project/add_material.html', context)


def change_project_status(request, project_id):
    """修改项目状态为募捐中"""
    service = ProjectService()

    # 验证项目存在
    project = service.get_project(project_id)
    if not project:
        return render(request, 'charity_app/404.html', status=404)

    if request.method == 'POST':
        try:
            # 获取要修改的状态
            new_status = request.POST.get('new_status', '募捐中')

            # 修改项目状态
            success = service.change_project_status(project_id, new_status)

            if success:
                messages.success(request, f'项目状态已修改为 {new_status}')
            else:
                messages.error(request, '状态修改失败')

            return redirect('project_detail', project_id=project_id)

        except ValueError as e:
            messages.error(request, str(e))
            return redirect('project_detail', project_id=project_id)
        except Exception as e:
            messages.error(request, f'修改失败: {str(e)}')
            return redirect('project_detail', project_id=project_id)

    # GET请求显示确认页面
    current_status = project['project_status']
    status_options = ['未开始', '募捐中', '发放中', '已结束']
    available_statuses = [s for s in status_options if s != current_status]

    context = {
        'project': project,
        'current_status': current_status,
        'available_statuses': available_statuses
    }
    return render(request, 'charity_app/project/change_status.html', context)


def distribution_history(request, project_id=None):
    """发放记录"""
    service = ProjectService()

    page = int(request.GET.get('page', 1))

    if project_id:
        # 特定项目的发放记录
        project = service.get_project(project_id)
        if not project:
            return render(request, 'charity_app/404.html', status=404)

        distributions = service.get_distribution_history(project_id=project_id, page=page)

        context = {
            'project': project,
            'distributions': distributions,
            'current_page': page,
            'is_project_specific': True
        }
    else:
        # 所有项目的发放记录
        distributions = service.get_distribution_history(project_id=None, page=page)

        context = {
            'distributions': distributions,
            'current_page': page,
            'is_project_specific': False
        }

    return render(request, 'charity_app/project/distribution_history.html', context)


def donation_history(request, project_id=None):
    """捐赠记录"""
    service = ProjectService()

    page = int(request.GET.get('page', 1))

    if project_id:
        # 特定项目的捐赠记录
        project = service.get_project(project_id)
        if not project:
            return render(request, 'charity_app/404.html', status=404)

        donations = service.get_donation_history(project_id=project_id, page=page)

        # 计算统计信息
        total_donation = sum(float(d.get('quantity', 0)) for d in donations)

        # 统计物资种类 - 去重统计 material_id
        material_ids = set()
        for d in donations:
            material_id = d.get('material_id')
            if material_id:
                material_ids.add(material_id)
        material_count = len(material_ids)

        # 统计捐赠人数 - 去重统计 donor_id
        donor_ids = set()
        for d in donations:
            donor_id = d.get('donor_id')
            if donor_id:
                donor_ids.add(donor_id)
        donor_count = len(donor_ids)

        context = {
            'project': project,
            'donations': donations,
            'total_donation': total_donation,
            'material_count': material_count,  # 新增物资种类统计
            'donor_count': donor_count,  # 新增捐赠人数统计
            'current_page': page,
            'is_project_specific': True
        }
    else:
        # 所有项目的捐赠记录
        donations = service.get_donation_history(project_id=None, page=page)

        # 计算统计信息
        total_donation = sum(float(d.get('quantity', 0)) for d in donations)

        # 统计物资种类
        material_ids = set()
        for d in donations:
            material_id = d.get('material_id')
            if material_id:
                material_ids.add(material_id)
        material_count = len(material_ids)

        # 统计捐赠人数
        donor_ids = set()
        for d in donations:
            donor_id = d.get('donor_id')
            if donor_id:
                donor_ids.add(donor_id)
        donor_count = len(donor_ids)

        context = {
            'donations': donations,
            'total_donation': total_donation,
            'material_count': material_count,  # 新增物资种类统计
            'donor_count': donor_count,  # 新增捐赠人数统计
            'current_page': page,
            'is_project_specific': False
        }

    return render(request, 'charity_app/project/donation_history.html', context)

def distribute_material(request, project_id):
    """向受助者发放物资"""
    project_service = ProjectService()
    beneficiary_service = BeneficiaryService()

    # 验证项目存在
    project = project_service.get_project(project_id)
    if not project:
        return render(request, 'charity_app/404.html', status=404)

    if request.method == 'POST':
        try:
            beneficiary_id = request.POST.get('beneficiary_id')
            material_id = request.POST.get('material_id')
            quantity = request.POST.get('quantity')

            # 验证必需字段
            if not beneficiary_id:
                messages.error(request, '请选择受助者')
                return redirect('project_distribute', project_id=project_id)

            if not material_id:
                messages.error(request, '请选择物资')
                return redirect('project_distribute', project_id=project_id)

            if not quantity or float(quantity) <= 0:
                messages.error(request, '发放数量必须大于0')
                return redirect('project_distribute', project_id=project_id)

            # 执行发放
            result = project_service.distribute_material(
                project_id=int(project_id),
                beneficiary_id=int(beneficiary_id),
                material_id=int(material_id),
                quantity=float(quantity)
            )

            if result['success']:
                messages.success(request, result['message'])
                return redirect('distribution_flow', distribution_id=result['distribution_id'])
            else:
                messages.error(request, result['error'])
                return redirect('project_distribute', project_id=project_id)

        except Exception as e:
            messages.error(request, f'发放失败: {str(e)}')
            return redirect('project_distribute', project_id=project_id)

    # GET请求显示表单
    # 获取项目可发放物资
    project_stock = project_service.get_project_stock(project_id)
    available_materials = [item for item in project_stock if item['stock_quantity'] > 0]

    # 获取所有受助者
    beneficiaries = beneficiary_service.list_beneficiaries(page=1, page_size=100)

    context = {
        'project': project,
        'available_materials': available_materials,
        'beneficiaries': beneficiaries,
        'has_materials': len(available_materials) > 0,
        'has_beneficiaries': len(beneficiaries) > 0
    }
    return render(request, 'charity_app/project/distribute.html', context)


def distribution_flow(request, distribution_id):
    """发放物资追溯"""
    service = ProjectService()

    try:
        flow_info = service.get_distribution_flow(distribution_id)

        if not flow_info['success']:
            messages.error(request, flow_info['error'])
            return redirect('project_list')

        context = {
            'distribution_info': flow_info['distribution_info'],
            'donation_sources': flow_info['donation_sources'],
            'has_sources': flow_info['has_sources']
        }
        return render(request, 'charity_app/project/distribution_flow.html', context)

    except Exception as e:
        messages.error(request, f'加载发放流向失败: {str(e)}')
        return redirect('project_list')


def get_materials_by_project(request, project_id):
    """根据项目获取可发放的物资列表（AJAX接口）"""
    try:
        service = ProjectService()
        project_stock = service.get_project_stock(project_id)
        available_materials = [item for item in project_stock if item['stock_quantity'] > 0]

        return JsonResponse({
            'success': True,
            'materials': available_materials
        })
    except Exception as e:
        return JsonResponse({
            'success': False,
            'message': f'获取物资列表失败: {str(e)}'
        })