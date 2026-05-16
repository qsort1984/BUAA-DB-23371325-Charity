# charity_app/views/beneficiary_views.py
# - beneficiary_list()       # 显示受助者列表（支持搜索/过滤）
# - beneficiary_detail()     # 显示单个受助者详情（含发放历史）
# - beneficiary_create()     # 创建受助者表单
# - beneficiary_update()     # 更新受助者表单
# - beneficiary_delete()     # 删除确认和执行
# - beneficiary_donation_source() # 以单个受助者视角查询物资来源
# - search_beneficiaries()   # 搜索受助者（AJAX接口）
# - get_beneficiary_summary() # 获取受助者汇总统计（可选，用于仪表板）

from django.shortcuts import render, redirect
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.contrib import messages
from ..services.beneficiary_service import BeneficiaryService
from ..services.donor_service import DonorService


# ============= 受助者管理 =============

def beneficiary_list(request):
    """显示受助者列表（支持搜索/过滤）"""
    service = BeneficiaryService()

    # 获取查询参数
    page = int(request.GET.get('page', 1))
    name = request.GET.get('name', '')
    region = request.GET.get('region', '')
    difficulty_level = request.GET.get('difficulty_level', '')

    # 构建过滤条件
    filters = {}
    if name:
        filters['name'] = name
    if region:
        filters['region'] = region
    if difficulty_level:
        filters['difficulty_level'] = difficulty_level

    # 获取受助者列表
    beneficiaries = service.list_beneficiaries(page=page, filters=filters)

    # 获取可用的困难等级（用于过滤下拉框）
    difficulties = ['低', '中', '高']  # 根据实际情况调整

    context = {
        'beneficiaries': beneficiaries,
        'name_filter': name,
        'region_filter': region,
        'difficulty_filter': difficulty_level,
        'difficulties': difficulties,
        'current_page': page
    }
    return render(request, 'charity_app/beneficiary/list.html', context)


def beneficiary_detail(request, beneficiary_id):
    """显示单个受助者详情（含发放历史）"""
    service = BeneficiaryService()

    # 获取受助者信息
    beneficiary = service.get_beneficiary(beneficiary_id)
    if not beneficiary:
        return render(request, 'charity_app/404.html', status=404)

    # 获取受助者统计信息
    beneficiary_stats = service.get_beneficiary_stats(beneficiary_id)

    # 获取最近发放记录
    recent_distributions = service.get_recent_distributions(beneficiary_id, limit=10)

    context = {
        'beneficiary': beneficiary,
        'beneficiary_stats': beneficiary_stats or {},
        'recent_distributions': recent_distributions,
        'has_distributions': len(recent_distributions) > 0
    }
    return render(request, 'charity_app/beneficiary/detail.html', context)


def beneficiary_create(request):
    """创建受助者表单"""
    if request.method == 'POST':
        service = BeneficiaryService()

        try:
            # 获取表单数据
            beneficiary_data = {
                'beneficiary_name': request.POST.get('beneficiary_name'),
                'beneficiary_region': request.POST.get('beneficiary_region'),
                'difficulty_level': request.POST.get('difficulty_level') or None
            }

            # 验证必需字段
            if not beneficiary_data['beneficiary_name']:
                messages.error(request, '受助者姓名不能为空')
                return render(request, 'charity_app/beneficiary/create.html',
                              {'form_data': beneficiary_data})

            if not beneficiary_data['beneficiary_region']:
                messages.error(request, '所在地区不能为空')
                return render(request, 'charity_app/beneficiary/create.html',
                              {'form_data': beneficiary_data})

            # 创建受助者
            beneficiary_id = service.create_beneficiary(beneficiary_data)

            messages.success(request, '受助者创建成功')
            return redirect('beneficiary_detail', beneficiary_id=beneficiary_id)

        except Exception as e:
            messages.error(request, f'创建失败: {str(e)}')
            return render(request, 'charity_app/beneficiary/create.html',
                          {'form_data': request.POST.dict()})

    # GET请求显示表单
    difficulties = ['低', '中', '高']  # 困难等级选项
    return render(request, 'charity_app/beneficiary/create.html',
                  {'difficulties': difficulties})


def beneficiary_update(request, beneficiary_id):
    """更新受助者表单"""
    service = BeneficiaryService()

    # 获取受助者信息
    beneficiary = service.get_beneficiary(beneficiary_id)
    if not beneficiary:
        return render(request, 'charity_app/404.html', status=404)

    if request.method == 'POST':
        try:
            # 获取更新数据
            update_data = {
                'beneficiary_name': request.POST.get('beneficiary_name'),
                'beneficiary_region': request.POST.get('beneficiary_region'),
                'difficulty_level': request.POST.get('difficulty_level') or None
            }

            # 验证必需字段
            if not update_data['beneficiary_name']:
                messages.error(request, '受助者姓名不能为空')
                return render(request, 'charity_app/beneficiary/update.html', {
                    'beneficiary': beneficiary,
                    'difficulties': ['低', '中', '高'],
                    'form_data': update_data
                })

            if not update_data['beneficiary_region']:
                messages.error(request, '所在地区不能为空')
                return render(request, 'charity_app/beneficiary/update.html', {
                    'beneficiary': beneficiary,
                    'difficulties': ['低', '中', '高'],
                    'form_data': update_data
                })

            # 更新受助者
            success = service.update_beneficiary(beneficiary_id, update_data)

            if success:
                messages.success(request, '受助者信息更新成功')
            else:
                messages.warning(request, '没有更新任何信息')

            return redirect('beneficiary_detail', beneficiary_id=beneficiary_id)

        except Exception as e:
            messages.error(request, f'更新失败: {str(e)}')
            return render(request, 'charity_app/beneficiary/update.html', {
                'beneficiary': beneficiary,
                'difficulties': ['低', '中', '高'],
                'form_data': request.POST.dict()
            })

    # GET请求显示表单
    difficulties = ['低', '中', '高']  # 困难等级选项
    return render(request, 'charity_app/beneficiary/update.html', {
        'beneficiary': beneficiary,
        'difficulties': difficulties
    })


@csrf_exempt
def beneficiary_delete(request, beneficiary_id):
    """删除确认和执行"""
    service = BeneficiaryService()

    # 获取受助者信息
    beneficiary = service.get_beneficiary(beneficiary_id)
    if not beneficiary:
        return render(request, 'charity_app/404.html', status=404)

    if request.method == 'POST':
        try:
            # 删除受助者
            success = service.delete_beneficiary(beneficiary_id)

            if success:
                messages.success(request, '受助者删除成功')
                return redirect('beneficiary_list')
            else:
                messages.error(request, '删除失败')
                return redirect('beneficiary_detail', beneficiary_id=beneficiary_id)

        except ValueError as e:
            messages.error(request, str(e))
            return redirect('beneficiary_detail', beneficiary_id=beneficiary_id)
        except Exception as e:
            messages.error(request, f'删除失败: {str(e)}')
            return redirect('beneficiary_detail', beneficiary_id=beneficiary_id)

    # GET请求显示确认页面
    # 检查是否有发放记录
    distributions = service.get_recent_distributions(beneficiary_id, limit=5)
    has_distributions = len(distributions) > 0

    return render(request, 'charity_app/beneficiary/delete.html', {
        'beneficiary': beneficiary,
        'has_distributions': has_distributions,
        'recent_distributions': distributions[:3]  # 显示最近3条记录
    })


# ============= 物资来源查询 =============

def beneficiary_donation_source(request, beneficiary_id):
    """以单个受助者视角查询物资来源"""
    service = BeneficiaryService()

    # 验证受助者存在
    beneficiary = service.get_beneficiary(beneficiary_id)
    if not beneficiary:
        return render(request, 'charity_app/404.html', status=404)

    # 获取捐赠来源信息
    donation_sources = service.get_donation_source(beneficiary_id)

    # 获取受助者统计信息
    beneficiary_stats = service.get_beneficiary_stats(beneficiary_id)

    context = {
        'beneficiary': beneficiary,
        'donation_sources': donation_sources,
        'beneficiary_stats': beneficiary_stats or {},
        'has_sources': len(donation_sources) > 0
    }
    return render(request, 'charity_app/beneficiary/donation_source.html', context)


# ============= 搜索功能 =============

def search_beneficiaries(request):
    """搜索受助者（AJAX接口）"""
    if request.method == 'GET':
        try:
            keyword = request.GET.get('keyword', '')
            if not keyword or len(keyword.strip()) < 1:
                return JsonResponse({'success': False, 'message': '请输入搜索关键词'})

            service = BeneficiaryService()
            results = service.search_beneficiaries(keyword.strip(), limit=20)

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


def get_beneficiary_summary(request):
    """获取受助者汇总统计（可选，用于仪表板）"""
    try:
        service = BeneficiaryService()
        summary = service.get_beneficiary_summary()

        return JsonResponse({
            'success': True,
            'summary': summary or {}
        })
    except Exception as e:
        return JsonResponse({
            'success': False,
            'message': f'获取统计失败: {str(e)}'
        })