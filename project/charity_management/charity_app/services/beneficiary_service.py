# charity_app/services/beneficiary_service.py
# - create_beneficiary()      # 创建受助者
# - get_beneficiary()         # 获取单个受助者
# - list_beneficiaries()      # 分页列表（支持过滤：地区、困难等级）
# - update_beneficiary()      # 更新信息
# - delete_beneficiary()      # 删除（需检查是否有关联发放记录）
# - get_beneficiary_stats()   # 获取统计信息（总受助次数）
# - get_donation_source()     # 捐赠来源查询
# - search_beneficiaries()    # 搜索受助者
# - get_recent_distributions() # 获取最近发放记录（辅助方法）
# - get_beneficiary_summary()  # 获取受助者汇总统计（可选）

from .database_manager import CharityDatabaseManager
import logging

logger = logging.getLogger(__name__)


class BeneficiaryService:
    def __init__(self):
        self.db = CharityDatabaseManager()

    def create_beneficiary(self, beneficiary_data):
        """创建受助者"""
        try:
            sql = """
                INSERT INTO Beneficiary (beneficiary_name, beneficiary_region, difficulty_level)
                VALUES (%s, %s, %s)
            """
            params = (
                beneficiary_data['beneficiary_name'],
                beneficiary_data['beneficiary_region'],
                beneficiary_data.get('difficulty_level')
            )

            beneficiary_id = self.db.execute_sql(sql, params, fetch=False)
            return beneficiary_id
        except Exception as e:
            logger.error(f"创建受助者失败: {e}")
            raise

    def get_beneficiary(self, beneficiary_id):
        """获取单个受助者"""
        try:
            sql = "SELECT * FROM Beneficiary WHERE beneficiary_id = %s"
            result = self.db.execute_sql(sql, [beneficiary_id])
            return result[0] if result else None
        except Exception as e:
            logger.error(f"获取受助者失败: {e}")
            raise

    def list_beneficiaries(self, page=1, page_size=20, filters=None):
        """分页列表（支持过滤：地区、困难等级）"""
        try:
            filters = filters or {}
            where_conditions = []
            params = []

            if filters.get('name'):
                where_conditions.append("beneficiary_name LIKE %s")
                params.append(f"%{filters['name']}%")

            if filters.get('region'):
                where_conditions.append("beneficiary_region LIKE %s")
                params.append(f"%{filters['region']}%")

            if filters.get('difficulty_level'):
                where_conditions.append("difficulty_level = %s")
                params.append(filters['difficulty_level'])

            where_clause = " WHERE " + " AND ".join(where_conditions) if where_conditions else ""

            sql = f"""
                SELECT * FROM Beneficiary 
                {where_clause}
                ORDER BY created_at DESC 
                LIMIT %s OFFSET %s
            """
            params.extend([page_size, (page - 1) * page_size])

            return self.db.execute_sql(sql, params)
        except Exception as e:
            logger.error(f"获取受助者列表失败: {e}")
            raise

    def update_beneficiary(self, beneficiary_id, update_data):
        """更新信息"""
        try:
            set_clauses = []
            params = []

            allowed_fields = ['beneficiary_name', 'beneficiary_region', 'difficulty_level']
            for field, value in update_data.items():
                if field in allowed_fields and value is not None:
                    set_clauses.append(f"{field} = %s")
                    params.append(value)

            if not set_clauses:
                raise ValueError("没有有效的更新字段")

            params.append(beneficiary_id)

            sql = f"""
                UPDATE Beneficiary 
                SET {', '.join(set_clauses)}
                WHERE beneficiary_id = %s
            """

            affected_rows = self.db.execute_sql(sql, params, fetch=False)
            return affected_rows > 0
        except Exception as e:
            logger.error(f"更新受助者失败: {e}")
            raise

    def delete_beneficiary(self, beneficiary_id):
        """删除（需检查是否有关联发放记录）"""
        try:
            # 检查是否有发放记录
            check_sql = """
                SELECT COUNT(*) as distribution_count 
                FROM Distribution 
                WHERE beneficiary_id = %s
            """
            result = self.db.execute_sql(check_sql, [beneficiary_id])

            if result and result[0].get('distribution_count', 0) > 0:
                raise ValueError("该受助者已有发放记录，无法删除")

            sql = "DELETE FROM Beneficiary WHERE beneficiary_id = %s"
            affected_rows = self.db.execute_sql(sql, [beneficiary_id], fetch=False)
            return affected_rows > 0
        except Exception as e:
            logger.error(f"删除受助者失败: {e}")
            raise

    def get_beneficiary_stats(self, beneficiary_id):
        """获取统计信息（总受助次数）"""
        try:
            sql = """
                SELECT 
                    b.beneficiary_id,
                    b.beneficiary_name,
                    COUNT(DISTINCT d.distribution_id) as distribution_count,
                    COUNT(DISTINCT d.project_id) as project_count,
                    COUNT(DISTINCT d.material_id) as material_count,
                    COALESCE(SUM(d.quantity), 0) as total_quantity,
                    MIN(d.distribution_time) as first_distribution,
                    MAX(d.distribution_time) as latest_distribution
                FROM Beneficiary b
                LEFT JOIN Distribution d ON b.beneficiary_id = d.beneficiary_id
                WHERE b.beneficiary_id = %s
                GROUP BY b.beneficiary_id, b.beneficiary_name
            """
            result = self.db.execute_sql(sql, [beneficiary_id])
            return result[0] if result else None
        except Exception as e:
            logger.error(f"获取受助者统计失败: {e}")
            raise

    def get_donation_source(self, beneficiary_id):
        """捐赠来源查询 - 获取受助者的物资来源"""
        try:
            sql = """
                SELECT 
                    DISTINCT
                    dor.donor_id,
                    dor.donor_name,
                    dor.is_anonymous,
                    d.donation_id,
                    d.donation_time,
                    p.project_name,
                    m.material_name,
                    m.unit,
                    ds.distribution_time,
                    ds.quantity as distributed_quantity,
                    dd.linked_quantity as donation_linked_quantity
                FROM Distribution ds
                JOIN DonationDistribution dd ON ds.distribution_id = dd.distribution_id
                JOIN Donation d ON dd.donation_id = d.donation_id
                JOIN Donor dor ON d.donor_id = dor.donor_id
                JOIN Project p ON ds.project_id = p.project_id
                JOIN Material m ON ds.material_id = m.material_id
                WHERE ds.beneficiary_id = %s
                ORDER BY ds.distribution_time DESC
            """
            result = self.db.execute_sql(sql, [beneficiary_id])
            return result
        except Exception as e:
            logger.error(f"查询捐赠来源失败: {e}")
            raise

    def search_beneficiaries(self, keyword, limit=20):
        """搜索受助者"""
        try:
            sql = """
                SELECT 
                    beneficiary_id,
                    beneficiary_name,
                    beneficiary_region,
                    difficulty_level,
                    created_at
                FROM Beneficiary 
                WHERE beneficiary_name LIKE %s 
                   OR beneficiary_region LIKE %s
                ORDER BY beneficiary_name
                LIMIT %s
            """
            params = [f"%{keyword}%", f"%{keyword}%", limit]
            return self.db.execute_sql(sql, params)
        except Exception as e:
            logger.error(f"搜索受助者失败: {e}")
            raise

    def get_recent_distributions(self, beneficiary_id, limit=10):
        """获取最近发放记录（辅助方法）"""
        try:
            sql = """
                SELECT 
                    d.distribution_id,
                    d.distribution_time,
                    p.project_name,
                    m.material_name,
                    m.unit,
                    d.quantity,
                    d.created_at
                FROM Distribution d
                JOIN Project p ON d.project_id = p.project_id
                JOIN Material m ON d.material_id = m.material_id
                WHERE d.beneficiary_id = %s
                ORDER BY d.distribution_time DESC
                LIMIT %s
            """
            result = self.db.execute_sql(sql, [beneficiary_id, limit])
            return result
        except Exception as e:
            logger.error(f"获取最近发放记录失败: {e}")
            raise

    def get_beneficiary_summary(self):
        """获取受助者汇总统计（可选）"""
        try:
            sql = """
                SELECT 
                    COUNT(*) as total_count,
                    COUNT(DISTINCT beneficiary_region) as region_count,
                    COUNT(DISTINCT difficulty_level) as difficulty_level_count,
                    MIN(created_at) as oldest,
                    MAX(created_at) as newest
                FROM Beneficiary
            """
            result = self.db.execute_sql(sql)
            return result[0] if result else None
        except Exception as e:
            logger.error(f"获取受助者汇总统计失败: {e}")
            raise