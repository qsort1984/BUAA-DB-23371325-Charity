# charity_app/views/dashboard_views.py
from django.shortcuts import render
from django.http import JsonResponse
from ..services.donor_service import DonorService
from ..services.beneficiary_service import BeneficiaryService
from ..services.project_service import ProjectService


def dashboard_index(request):
    """仪表板首页 - 显示核心统计"""
    try:
        # 初始化服务
        donor_service = DonorService()
        beneficiary_service = BeneficiaryService()
        project_service = ProjectService()

        # 获取核心统计数据
        context = {
            'donor_count': get_donor_count(donor_service),
            'beneficiary_count': get_beneficiary_count(beneficiary_service),
            'project_count': get_project_count(project_service),
            'active_project_count': get_active_project_count(project_service),
            'recent_donations': get_recent_donations_simple(donor_service),
            'recent_distributions': get_recent_distributions_simple(project_service),
        }

        return render(request, 'charity_app/dashboard.html', context)

    except Exception as e:
        return render(request, 'charity_app/dashboard.html', {
            'error': f'加载数据失败: {str(e)}'
        })


def get_donor_count(service):
    """获取捐赠者总数"""
    try:
        # 使用COUNT查询获取准确总数
        sql = "SELECT COUNT(*) as total FROM Donor"
        result = service.db.execute_sql(sql)
        if result and len(result) > 0:
            return result[0].get('total', 0)
        return 0
    except Exception as e:
        print(f"获取捐赠者总数失败: {e}")
        return 0


def get_beneficiary_count(service):
    """获取受助者总数"""
    try:
        sql = "SELECT COUNT(*) as total FROM Beneficiary"
        result = service.db.execute_sql(sql)
        if result and len(result) > 0:
            return result[0].get('total', 0)
        return 0
    except Exception as e:
        print(f"获取受助者总数失败: {e}")
        return 0


def get_project_count(service):
    """获取项目总数"""
    try:
        sql = "SELECT COUNT(*) as total FROM Project"
        result = service.db.execute_sql(sql)
        if result and len(result) > 0:
            return result[0].get('total', 0)
        return 0
    except Exception as e:
        print(f"获取项目总数失败: {e}")
        return 0


def get_active_project_count(service):
    """获取活跃项目数（募捐中 + 发放中）"""
    try:
        sql = """
            SELECT COUNT(*) as total 
            FROM Project 
            WHERE project_status IN ('募捐中', '发放中')
        """
        result = service.db.execute_sql(sql)
        if result and len(result) > 0:
            return result[0].get('total', 0)
        return 0
    except Exception as e:
        print(f"获取活跃项目数失败: {e}")
        return 0


def get_recent_donations_simple(service, limit=5):
    """获取最近捐赠记录（简化版）"""
    try:
        # 获取第一个捐赠者的捐赠历史作为示例
        donors = service.list_donors(page=1, page_size=1)
        if donors:
            donor_id = donors[0]['donor_id']
            history = service.get_donor_donation_history(donor_id, page=1, page_size=limit)
            return history.get('donations', [])
        return []
    except:
        return []


def get_recent_distributions_simple(service, limit=5):
    """获取最近发放记录（简化版）"""
    try:
        distributions = service.get_distribution_history(project_id=None, page=1, page_size=limit)
        return distributions[:limit] if distributions else []
    except:
        return []