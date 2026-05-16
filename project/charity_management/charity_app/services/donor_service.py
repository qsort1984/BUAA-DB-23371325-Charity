# charity_app/services/donor_service.py
from .database_manager import CharityDatabaseManager
import logging
from datetime import datetime

#  捐赠者管理
# - create_donor()            # 创建捐赠者
# - get_donor()               # 获取捐赠者
# - list_donors()             # 分页列表（支持匿名筛选）
# - update_donor()            # 更新信息
# - delete_donor()            # 删除（需检查是否有捐赠记录）
#
#  捐赠业务
# - donate_to_project()       # 向项目捐赠物资（核心业务）
# - get_donor_donation_history()  # 捐赠历史
# - get_donor_stats()         # 捐赠统计
# - get_donation_flow()       # 捐赠流向追踪
# - get_active_projects()     # 获取可捐赠的活跃项目
# - get_available_materials() # 获取可捐赠物资列表
logger = logging.getLogger(__name__)

class DonorService:
    def __init__(self):
        self.db = CharityDatabaseManager()

    # ============= 捐赠者管理 =============

    def create_donor(self, donor_data):
        """创建捐赠者"""
        sql = """
            INSERT INTO Donor (donor_name, donor_contact, is_anonymous)
            VALUES (%s, %s, %s)
        """
        params = (
            donor_data['donor_name'],
            donor_data.get('donor_contact'),
            donor_data.get('is_anonymous', False)
        )
        return self.db.execute_sql(sql, params, fetch=False)

    def get_donor(self, donor_id):
        """获取捐赠者详情"""
        sql = "SELECT * FROM Donor WHERE donor_id = %s"
        result = self.db.execute_sql(sql, [donor_id])
        return result[0] if result else None

    def list_donors(self, page=1, page_size=20, filters=None):
        """分页获取捐赠者列表"""
        filters = filters or {}
        where_conditions = []
        params = []

        if filters.get('name'):
            where_conditions.append("donor_name LIKE %s")
            params.append(f"%{filters['name']}%")

        if filters.get('anonymous') is not None:
            where_conditions.append("is_anonymous = %s")
            params.append(filters['anonymous'])

        where_clause = " WHERE " + " AND ".join(where_conditions) if where_conditions else ""

        sql = f"""
            SELECT * FROM Donor 
            {where_clause}
            ORDER BY created_at DESC 
            LIMIT %s OFFSET %s
        """
        params.extend([page_size, (page - 1) * page_size])

        return self.db.execute_sql(sql, params)

    def update_donor(self, donor_id, update_data):
        """更新捐赠者信息"""
        set_clauses = []
        params = []

        allowed_fields = ['donor_name', 'donor_contact', 'is_anonymous']
        for field, value in update_data.items():
            if field in allowed_fields:
                set_clauses.append(f"{field} = %s")
                params.append(value)

        if not set_clauses:
            raise ValueError("没有有效的更新字段")

        params.append(donor_id)
        sql = f"""
            UPDATE Donor 
            SET {', '.join(set_clauses)}
            WHERE donor_id = %s
        """
        return self.db.execute_sql(sql, params, fetch=False)

    def delete_donor(self, donor_id):
        """删除捐赠者"""
        try:
            # 检查是否有捐赠记录
            check_sql = """
                SELECT COUNT(*) as donation_count 
                FROM Donation 
                WHERE donor_id = %s
            """
            result = self.db.execute_sql(check_sql, [donor_id])

            if result and result[0]['donation_count'] > 0:
                raise ValueError("该捐赠者已有捐赠记录，无法删除")

            sql = "DELETE FROM Donor WHERE donor_id = %s"
            affected_rows = self.db.execute_sql(sql, [donor_id], fetch=False)
            return affected_rows > 0
        except Exception as e:
            logger.error(f"删除捐赠者失败: {e}")
            raise

    # ============= 捐赠业务 =============

    def donate_to_project(self, donor_id, project_id, material_id, quantity, batch_number=None):
        """
        捐赠者向项目捐赠物资
        返回: {'success': True/False, 'donation_id': xxx, 'message': 'xxx'}
        """
        try:
            print(f"=== 开始捐赠处理 ===")
            print(f"参数: donor_id={donor_id}, project_id={project_id}, material_id={material_id}, quantity={quantity}")

            # 1. 验证项目和物资是否存在
            print("1. 验证项目...")
            project_check = self.db.execute_sql(
                "SELECT project_id FROM Project WHERE project_id = %s AND project_status = '募捐中'",
                [project_id]
            )
            print(f"项目检查结果: {project_check}")
            if not project_check:
                return {'success': False, 'error': '项目不存在或已结束'}

            print("2. 验证物资...")
            material_check = self.db.execute_sql(
                "SELECT material_id FROM Material WHERE material_id = %s",
                [material_id]
            )
            print(f"物资检查结果: {material_check}")
            if not material_check:
                return {'success': False, 'error': '物资不存在'}

            # 2. 创建捐赠记录
            print("3. 创建捐赠记录...")
            donation_sql = """
                INSERT INTO Donation (
                    donation_time, donor_id, project_id, 
                    material_id, quantity, batch_number, status
                ) VALUES (NOW(), %s, %s, %s, %s, %s, '待发放')
            """

            # execute_sql 对于 INSERT 返回 lastrowid（整数）
            donation_id = self.db.execute_sql(
                donation_sql,
                [donor_id, project_id, material_id, quantity, batch_number],
                fetch=False  # fetch=False 对于 INSERT
            )

            print(f"获取到的捐赠ID（直接返回的整数）: {donation_id}, 类型: {type(donation_id)}")

            # donation_id 现在已经是整数，不需要 .get()
            if not donation_id:
                return {'success': False, 'error': '创建捐赠记录失败'}

            # 3. 更新项目物资库存
            print("4. 更新库存...")
            stock_sql = """
                INSERT INTO ProjectMaterial (project_id, material_id, stock_quantity)
                VALUES (%s, %s, %s)
                ON DUPLICATE KEY UPDATE 
                    stock_quantity = stock_quantity + VALUES(stock_quantity),
                    updated_at = NOW()
            """

            # 这里也返回整数（影响行数）
            stock_result = self.db.execute_sql(stock_sql, [project_id, material_id, quantity], fetch=False)
            print(f"库存更新结果（影响行数）: {stock_result}")

            # 4. 验证库存是否更新成功
            print("5. 验证库存更新...")
            verify_sql = """
                SELECT stock_quantity FROM ProjectMaterial 
                WHERE project_id = %s AND material_id = %s
            """
            verify_result = self.db.execute_sql(verify_sql, [project_id, material_id])
            print(f"库存验证结果: {verify_result}")

            print("6. 捐赠完成!")
            return {
                'success': True,
                'donation_id': donation_id,
                'message': f'成功捐赠 {quantity} 单位物资到项目'
            }

        except Exception as e:
            print(f"捐赠异常: {e}")
            import traceback
            traceback.print_exc()
            logger.error(f"捐赠失败: {e}")
            return {'success': False, 'error': str(e)}

    def get_donor_donation_history(self, donor_id, page=1, page_size=10):
        """获取捐赠者的捐赠历史"""
        try:
            sql = """
                SELECT 
                    d.donation_id,
                    d.donation_time,
                    d.project_id,
                    p.project_name,
                    p.project_status,
                    d.material_id,
                    m.material_name,
                    m.unit,
                    d.quantity,
                    d.batch_number,
                    d.status,
                    -- 已发放数量
                    COALESCE(SUM(dd.linked_quantity), 0) as distributed_quantity,
                    -- 剩余数量
                    d.quantity - COALESCE(SUM(dd.linked_quantity), 0) as remaining_quantity
                FROM Donation d
                JOIN Project p ON d.project_id = p.project_id
                JOIN Material m ON d.material_id = m.material_id
                LEFT JOIN DonationDistribution dd ON d.donation_id = dd.donation_id
                WHERE d.donor_id = %s
                GROUP BY d.donation_id, d.donation_time, d.project_id, p.project_name, 
                         p.project_status, d.material_id, m.material_name, m.unit, 
                         d.quantity, d.batch_number, d.status
                ORDER BY d.donation_time DESC
                LIMIT %s OFFSET %s
            """
            params = [donor_id, page_size, (page - 1) * page_size]
            donations = self.db.execute_sql(sql, params)

            # 获取总数
            count_sql = "SELECT COUNT(*) as total FROM Donation WHERE donor_id = %s"
            count_result = self.db.execute_sql(count_sql, [donor_id])
            total = count_result[0]['total'] if count_result else 0

            return {
                'donations': donations,
                'total': total,
                'page': page,
                'page_size': page_size,
                'total_pages': (total + page_size - 1) // page_size if page_size > 0 else 1
            }

        except Exception as e:
            logger.error(f"获取捐赠者捐赠历史失败: {e}")
            return {'donations': [], 'total': 0}

    def get_donor_stats(self, donor_id):
        """获取捐赠者的捐赠统计"""
        try:
            sql = """
                SELECT 
                    dor.donor_id,
                    dor.donor_name,
                    COUNT(DISTINCT d.donation_id) as total_donations,
                    COALESCE(SUM(d.quantity), 0) as total_quantity,
                    COUNT(DISTINCT d.project_id) as projects_supported,
                    COUNT(DISTINCT d.material_id) as material_types,
                    MIN(d.donation_time) as first_donation,
                    MAX(d.donation_time) as last_donation
                FROM Donor dor
                LEFT JOIN Donation d ON dor.donor_id = d.donor_id
                WHERE dor.donor_id = %s
                GROUP BY dor.donor_id, dor.donor_name
            """
            result = self.db.execute_sql(sql, [donor_id])
            return result[0] if result else None
        except Exception as e:
            logger.error(f"获取捐赠者统计失败: {e}")
            return None

    def get_donation_flow(self, donation_id):
        """查询捐赠流向"""
        try:
            # 捐赠基本信息
            donation_sql = """
                SELECT 
                    d.donation_id,
                    d.donation_time,
                    dor.donor_id,
                    dor.donor_name,
                    dor.is_anonymous,
                    p.project_name,
                    m.material_name,
                    m.unit,
                    d.quantity as donated_quantity,
                    d.batch_number,
                    d.status,
                    COALESCE(SUM(dd.linked_quantity), 0) as distributed_quantity
                FROM Donation d
                JOIN Donor dor ON d.donor_id = dor.donor_id
                JOIN Project p ON d.project_id = p.project_id
                JOIN Material m ON d.material_id = m.material_id
                LEFT JOIN DonationDistribution dd ON d.donation_id = dd.donation_id
                WHERE d.donation_id = %s
                GROUP BY d.donation_id, d.donation_time, dor.donor_name, 
                         dor.is_anonymous, p.project_name, m.material_name, 
                         m.unit, d.quantity, d.batch_number, d.status
            """
            donation_result = self.db.execute_sql(donation_sql, [donation_id])

            if not donation_result:
                return {'success': False, 'error': '捐赠记录不存在'}

            donation_info = donation_result[0]

            # 发放流向
            flow_sql = """
                SELECT 
                    b.beneficiary_name,
                    b.beneficiary_region,
                    ds.distribution_time,
                    ds.quantity as distributed_quantity,
                    dd.linked_quantity,
                    dd.created_at as link_time
                FROM DonationDistribution dd
                JOIN Distribution ds ON dd.distribution_id = ds.distribution_id
                JOIN Beneficiary b ON ds.beneficiary_id = b.beneficiary_id
                WHERE dd.donation_id = %s
                ORDER BY ds.distribution_time DESC
            """
            flow_list = self.db.execute_sql(flow_sql, [donation_id])

            return {
                'success': True,
                'donation_info': donation_info,
                'distribution_flow': flow_list
            }

        except Exception as e:
            logger.error(f"查询捐赠流向失败: {e}")
            return {'success': False, 'error': str(e)}

    def get_active_projects(self):
        """获取可捐赠的活跃项目"""
        try:
            sql = """
                SELECT 
                    project_id,
                    project_name,
                    project_description,
                    project_status
                FROM Project
                WHERE project_status = '募捐中'
                ORDER BY project_name
            """
            return self.db.execute_sql(sql)
        except Exception as e:
            logger.error(f"获取活跃项目失败: {e}")
            return []

    def get_available_materials(self, project_id=None):
        """获取可捐赠物资列表"""
        try:
            if project_id:
                # 获取项目物资库存信息 - 只返回该项目配置的物资
                sql = """
                    SELECT 
                        m.material_id,
                        m.material_name,
                        m.unit,
                        COALESCE(pm.stock_quantity, 0) as stock_quantity,
                        COALESCE(pm.target_quantity, 0) as target_quantity,
                        CASE 
                            WHEN COALESCE(pm.target_quantity, 0) > 0 
                            THEN ROUND(COALESCE(pm.stock_quantity, 0) * 100.0 / pm.target_quantity, 2)
                            ELSE 0
                        END as completion_percent
                    FROM ProjectMaterial pm
                    JOIN Material m ON pm.material_id = m.material_id
                    WHERE pm.project_id = %s
                    ORDER BY m.material_name
                """
                results = self.db.execute_sql(sql, [project_id])

                # 确保返回字典格式
                if results and isinstance(results, list) and results:
                    if not isinstance(results[0], dict):
                        columns = ['material_id', 'material_name', 'unit', 'stock_quantity',
                                   'target_quantity', 'completion_percent']
                        return [dict(zip(columns, row)) for row in results]

                return results or []

            else:
                # 获取所有物资（不需要project_id时）
                sql = """
                    SELECT 
                        material_id,
                        material_name,
                        unit
                    FROM Material
                    ORDER BY material_name
                """
                results = self.db.execute_sql(sql)

                # 确保返回字典格式
                if results and isinstance(results, list) and results:
                    if not isinstance(results[0], dict):
                        columns = ['material_id', 'material_name', 'unit']
                        return [dict(zip(columns, row)) for row in results]

                return results or []

        except Exception as e:
            logger.error(f"获取可捐赠物资失败: {e}")
            return []