# charity_app/views/material_views.py
# - material_list()         # 显示物资列表
# - material_detail()       # 显示物资详情
# - material_create()       # 新增物资表单
# - material_update()       # 更新物资表单
# - material_delete()       # 删除确认和执行
# - material_search()      # 物资搜索页面
# - search_materials_ajax() # 物资搜索（AJAX接口）
from django.shortcuts import render, redirect
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.contrib import messages
from ..services.material_service import MaterialService


def material_list(request):
    """显示物资列表"""
    service = MaterialService()

    # 获取查询参数
    page = int(request.GET.get('page', 1))
    name = request.GET.get('name', '')

    # 构建过滤条件
    filters = {}
    if name:
        filters['name'] = name

    # 获取物资列表
    materials = service.list_materials(page=page, filters=filters)

    context = {
        'materials': materials,
        'name_filter': name,
        'current_page': page
    }
    return render(request, 'charity_app/material/list.html', context)


def material_detail(request, material_id):
    """显示物资详情"""
    service = MaterialService()

    # 获取物资信息
    material = service.get_material(material_id)
    if not material:
        return render(request, 'charity_app/404.html', status=404)

    # 获取物资统计信息
    material_stats = service.get_material_stats(material_id)

    context = {
        'material': material,
        'material_stats': material_stats or {}
    }
    return render(request, 'charity_app/material/detail.html', context)


def material_create(request):
    """新增物资表单"""
    if request.method == 'POST':
        service = MaterialService()

        try:
            # 获取表单数据
            material_data = {
                'material_name': request.POST.get('material_name'),
                'unit': request.POST.get('unit')
            }

            # 验证必需字段
            if not material_data['material_name']:
                messages.error(request, '物资名称不能为空')
                return render(request, 'charity_app/material/create.html')

            if not material_data['unit']:
                messages.error(request, '计量单位不能为空')
                return render(request, 'charity_app/material/create.html')

            # 创建物资
            material_id = service.add_material(material_data)

            messages.success(request, '物资创建成功')
            return redirect('material_detail', material_id=material_id)

        except Exception as e:
            error_msg = str(e)
            if 'Duplicate entry' in error_msg or 'UNIQUE' in error_msg.upper():
                messages.error(request, '物资名称已存在')
            else:
                messages.error(request, f'创建失败: {error_msg}')
            return render(request, 'charity_app/material/create.html')

    return render(request, 'charity_app/material/create.html')


def material_update(request, material_id):
    """更新物资表单"""
    service = MaterialService()

    # 获取物资信息
    material = service.get_material(material_id)
    if not material:
        return render(request, 'charity_app/404.html', status=404)

    if request.method == 'POST':
        try:
            # 获取更新数据
            update_data = {
                'material_name': request.POST.get('material_name'),
                'unit': request.POST.get('unit')
            }

            # 验证必需字段
            if not update_data['material_name']:
                messages.error(request, '物资名称不能为空')
                return render(request, 'charity_app/material/update.html', {'material': material})

            if not update_data['unit']:
                messages.error(request, '计量单位不能为空')
                return render(request, 'charity_app/material/update.html', {'material': material})

            # 更新物资
            success = service.update_material(material_id, update_data)

            if success:
                messages.success(request, '物资信息更新成功')
            else:
                messages.warning(request, '没有更新任何信息')

            return redirect('material_detail', material_id=material_id)

        except Exception as e:
            error_msg = str(e)
            if 'Duplicate entry' in error_msg or 'UNIQUE' in error_msg.upper():
                messages.error(request, '物资名称已存在')
            else:
                messages.error(request, f'更新失败: {error_msg}')
            return render(request, 'charity_app/material/update.html', {'material': material})

    return render(request, 'charity_app/material/update.html', {'material': material})


@csrf_exempt
def material_delete(request, material_id):
    """删除确认和执行"""
    service = MaterialService()

    # 获取物资信息
    material = service.get_material(material_id)
    if not material:
        return render(request, 'charity_app/404.html', status=404)

    if request.method == 'POST':
        try:
            # 删除物资
            success = service.delete_material(material_id)

            if success:
                messages.success(request, '物资删除成功')
                return redirect('material_list')
            else:
                messages.error(request, '删除失败')
                return redirect('material_detail', material_id=material_id)

        except ValueError as e:
            messages.error(request, str(e))
            return redirect('material_detail', material_id=material_id)
        except Exception as e:
            messages.error(request, f'删除失败: {str(e)}')
            return redirect('material_detail', material_id=material_id)

    # GET请求显示确认页面
    return render(request, 'charity_app/material/delete.html', {'material': material})


def material_search(request):
    """物资搜索"""
    service = MaterialService()

    keyword = request.GET.get('keyword', '').strip()
    results = []

    if keyword:
        results = service.search_materials(keyword, limit=50)

    context = {
        'keyword': keyword,
        'results': results,
        'has_results': len(results) > 0
    }
    return render(request, 'charity_app/material/search.html', context)


def search_materials_ajax(request):
    """物资搜索（AJAX接口）"""
    if request.method == 'GET':
        try:
            keyword = request.GET.get('keyword', '').strip()
            if not keyword or len(keyword) < 1:
                return JsonResponse({'success': False, 'message': '请输入搜索关键词'})

            service = MaterialService()
            results = service.search_materials(keyword, limit=20)

            return JsonResponse({
                'success': True,
                'results': results,
                'count': len(results)
            })
        except Exception as e:
            return JsonResponse({
                'success': False,
                'message': f'搜索失败: {str(e)}'
            })

    return JsonResponse({'success': False, 'message': '方法不允许'})