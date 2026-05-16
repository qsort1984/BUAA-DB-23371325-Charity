# charity_app/services/material_service.py
# - add_material()           # 新增物资种类
# - get_material()           # 获取物资种类详情
# - list_materials()         # 分页列表
# - update_material()        # 更新物资信息
# - delete_material()        # 删除（需检查是否被使用）
# - search_materials()       # 搜索物资
# - get_material_stats()     # 获取物资统计信息


# charity_app/services/material_service.py
from .database_manager import CharityDatabaseManager
import logging

logger = logging.getLogger(__name__)


class MaterialService:
    def __init__(self):
        self.db = CharityDatabaseManager()

    def add_material(self, material_data):
        """新增物资种类"""
        try:
            sql = """
                INSERT INTO Material (material_name, unit)
                VALUES (%s, %s)
            """
            params = (
                material_data['material_name'],
                material_data['unit']
            )

            material_id = self.db.execute_sql(sql, params, fetch=False)
            return material_id
        except Exception as e:
            logger.error(f"新增物资种类失败: {e}")
            raise

    def get_material(self, material_id):
        """获取物资种类详情"""
        try:
            sql = "SELECT * FROM Material WHERE material_id = %s"
            result = self.db.execute_sql(sql, [material_id])
            return result[0] if result else None
        except Exception as e:
            logger.error(f"获取物资详情失败: {e}")
            raise

    def list_materials(self, page=1, page_size=100, filters=None):
        """分页列表"""
        try:
            filters = filters or {}
            where_conditions = []
            params = []

            if filters.get('name'):
                where_conditions.append("material_name LIKE %s")
                params.append(f"%{filters['name']}%")

            if filters.get('unit'):
                where_conditions.append("unit = %s")
                params.append(filters['unit'])

            where_clause = " WHERE " + " AND ".join(where_conditions) if where_conditions else ""

            sql = f"""
                SELECT 
                    m.*,
                    COUNT(DISTINCT d.donation_id) as donation_count,
                    COUNT(DISTINCT ds.distribution_id) as distribution_count,
                    COUNT(DISTINCT pm.project_id) as project_count
                FROM Material m
                LEFT JOIN Donation d ON m.material_id = d.material_id
                LEFT JOIN Distribution ds ON m.material_id = ds.material_id
                LEFT JOIN ProjectMaterial pm ON m.material_id = pm.material_id
                {where_clause}
                GROUP BY m.material_id, m.material_name, m.unit, m.created_at
                ORDER BY m.material_name
                LIMIT %s OFFSET %s
            """
            params.extend([page_size, (page - 1) * page_size])

            return self.db.execute_sql(sql, params)
        except Exception as e:
            logger.error(f"获取物资列表失败: {e}")
            raise

    def update_material(self, material_id, update_data):
        """更新物资信息"""
        try:
            # 检查物资是否存在
            material = self.get_material(material_id)
            if not material:
                raise ValueError("物资不存在")

            set_clauses = []
            params = []

            allowed_fields = ['material_name', 'unit']
            for field, value in update_data.items():
                if field in allowed_fields and value is not None:
                    set_clauses.append(f"{field} = %s")
                    params.append(value)

            if not set_clauses:
                raise ValueError("没有有效的更新字段")

            params.append(material_id)

            sql = f"""
                UPDATE Material 
                SET {', '.join(set_clauses)}
                WHERE material_id = %s
            """

            affected_rows = self.db.execute_sql(sql, params, fetch=False)
            return affected_rows > 0
        except Exception as e:
            logger.error(f"更新物资信息失败: {e}")
            raise

    def delete_material(self, material_id):
        """删除（需检查是否被使用）"""
        try:
            # 检查是否有使用记录
            check_sql = """
                SELECT 
                    (SELECT COUNT(*) FROM Donation WHERE material_id = %s) as donation_count,
                    (SELECT COUNT(*) FROM Distribution WHERE material_id = %s) as distribution_count,
                    (SELECT COUNT(*) FROM ProjectMaterial WHERE material_id = %s) as project_count
            """
            result = self.db.execute_sql(check_sql, [material_id, material_id, material_id])

            if result and (result[0].get('donation_count', 0) > 0 or
                           result[0].get('distribution_count', 0) > 0 or
                           result[0].get('project_count', 0) > 0):
                raise ValueError("该物资已被使用，无法删除")

            sql = "DELETE FROM Material WHERE material_id = %s"
            affected_rows = self.db.execute_sql(sql, [material_id], fetch=False)
            return affected_rows > 0
        except Exception as e:
            logger.error(f"删除物资失败: {e}")
            raise

    def search_materials(self, keyword, limit=20):
        """搜索物资"""
        try:
            sql = """
                SELECT 
                    material_id,
                    material_name,
                    unit,
                    created_at,
                    -- 使用统计
                    (SELECT COUNT(*) FROM Donation WHERE material_id = m.material_id) as donation_count,
                    (SELECT COUNT(*) FROM Distribution WHERE material_id = m.material_id) as distribution_count
                FROM Material m
                WHERE material_name LIKE %s
                ORDER BY material_name
                LIMIT %s
            """
            params = [f"%{keyword}%", limit]
            return self.db.execute_sql(sql, params)
        except Exception as e:
            logger.error(f"搜索物资失败: {e}")
            raise

    def get_material_stats(self, material_id=None):
        """获取物资统计信息"""
        try:
            if material_id:
                # 获取单个物资的详细统计
                sql = """
                    SELECT 
                        m.material_id,
                        m.material_name,
                        m.unit,
                        m.created_at,
                        -- 捐赠统计
                        COUNT(DISTINCT d.donation_id) as total_donations,
                        COUNT(DISTINCT d.donor_id) as total_donors,
                        COALESCE(SUM(d.quantity), 0) as total_donated,
                        -- 发放统计
                        COUNT(DISTINCT ds.distribution_id) as total_distributions,
                        COUNT(DISTINCT ds.beneficiary_id) as total_beneficiaries,
                        COALESCE(SUM(ds.quantity), 0) as total_distributed,
                        -- 项目统计
                        COUNT(DISTINCT pm.project_id) as total_projects,
                        COALESCE(SUM(pm.stock_quantity), 0) as total_stock,
                        -- 时间统计
                        MIN(d.donation_time) as first_donation,
                        MAX(d.donation_time) as last_donation,
                        MIN(ds.distribution_time) as first_distribution,
                        MAX(ds.distribution_time) as last_distribution
                    FROM Material m
                    LEFT JOIN Donation d ON m.material_id = d.material_id
                    LEFT JOIN Distribution ds ON m.material_id = ds.material_id
                    LEFT JOIN ProjectMaterial pm ON m.material_id = pm.material_id
                    WHERE m.material_id = %s
                    GROUP BY m.material_id, m.material_name, m.unit, m.created_at
                """
                result = self.db.execute_sql(sql, [material_id])
                return result[0] if result else None
            else:
                # 获取所有物资的汇总统计
                sql = """
                    SELECT 
                        COUNT(*) as total_count,
                        COUNT(DISTINCT unit) as unit_varieties,
                        MIN(created_at) as oldest,
                        MAX(created_at) as newest,
                        -- 最常用物资
                        (SELECT material_name FROM Material 
                         WHERE material_id = (
                             SELECT material_id FROM Donation 
                             GROUP BY material_id 
                             ORDER BY SUM(quantity) DESC 
                             LIMIT 1
                         )) as most_donated_material
                    FROM Material
                """
                result = self.db.execute_sql(sql)
                return result[0] if result else None
        except Exception as e:
            logger.error(f"获取物资统计失败: {e}")
            raise

