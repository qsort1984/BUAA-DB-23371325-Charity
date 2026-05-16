# charity_app/services/project_service.py

# 项目管理
# - create_project()         # 创建项目
# - get_project()           # 获取项目详情
# - list_projects()         # 分页列表（支持状态筛选）
# - update_project()        # 更新项目
# - delete_project()        # 删除项目（需检查关联记录）
# - get_project_materials() # 获取项目配置的物资列表

# 库存管理
# - add_material()          # 向项目中加入所需物资(含目标值)
# - change_project_status() # 修改项目状态
# - get_project_stock()    # 获取项目库存
# - get_stock_by_material() # 按物资查看库存
# - check_stock_available() # 检查库存是否充足

# 发放业务
# - distribute_material()   # 向受助者发放物资（核心业务）
# - _link_donation_to_distribution() # 关联捐赠记录到发放记录（私有方法）
# - get_donation_history()  # 获取捐赠记录
# - get_distribution_history() # 发放记录
# - get_project_stats()     # 项目统计（发放量、受助人数等）
# - get_distribution_flow() # 发放物资追溯（来自哪些捐赠）

# charity_app/services/project_service.py
from .database_manager import CharityDatabaseManager
import logging

logger = logging.getLogger(__name__)


class ProjectService:
    def __init__(self):
        self.db = CharityDatabaseManager()

    # ============= 项目管理 =============

    def create_project(self, project_data):
        """创建项目（状态默认为'未开始'）"""
        try:
            sql = """
                INSERT INTO Project (project_name, project_description, project_status)
                VALUES (%s, %s, %s)
            """
            params = (
                project_data['project_name'],
                project_data.get('project_description', ''),
                project_data.get('project_status', '未开始')
            )

            project_id = self.db.execute_sql(sql, params, fetch=False)
            return project_id
        except Exception as e:
            logger.error(f"创建项目失败: {e}")
            raise

    def get_project(self, project_id):
        """获取项目详情"""
        try:
            sql = "SELECT * FROM Project WHERE project_id = %s"
            result = self.db.execute_sql(sql, [project_id])
            return result[0] if result else None
        except Exception as e:
            logger.error(f"获取项目详情失败: {e}")
            raise

    def list_projects(self, page=1, page_size=20, filters=None):
        """分页列表（支持状态筛选）"""
        try:
            filters = filters or {}
            where_conditions = []
            params = []

            if filters.get('name'):
                where_conditions.append("project_name LIKE %s")
                params.append(f"%{filters['name']}%")

            if filters.get('status'):
                where_conditions.append("project_status = %s")
                params.append(filters['status'])

            where_clause = " WHERE " + " AND ".join(where_conditions) if where_conditions else ""

            sql = f"""
                SELECT * FROM Project 
                {where_clause}
                ORDER BY created_at DESC 
                LIMIT %s OFFSET %s
            """
            params.extend([page_size, (page - 1) * page_size])

            return self.db.execute_sql(sql, params)
        except Exception as e:
            logger.error(f"获取项目列表失败: {e}")
            raise

    def update_project(self, project_id, update_data):
        """更新项目"""
        try:
            set_clauses = []
            params = []

            allowed_fields = ['project_name', 'project_description', 'project_status']
            for field, value in update_data.items():
                if field in allowed_fields and value is not None:
                    set_clauses.append(f"{field} = %s")
                    params.append(value)

            if not set_clauses:
                raise ValueError("没有有效的更新字段")

            params.append(project_id)

            sql = f"""
                UPDATE Project 
                SET {', '.join(set_clauses)}
                WHERE project_id = %s
            """

            affected_rows = self.db.execute_sql(sql, params, fetch=False)
            return affected_rows > 0
        except Exception as e:
            logger.error(f"更新项目失败: {e}")
            raise

    def delete_project(self, project_id):
        """删除项目（需检查关联记录）"""
        try:
            # 检查是否有捐赠或发放记录
            check_sql = """
                SELECT 
                    (SELECT COUNT(*) FROM Donation WHERE project_id = %s) as donation_count,
                    (SELECT COUNT(*) FROM Distribution WHERE project_id = %s) as distribution_count,
                    (SELECT COUNT(*) FROM ProjectMaterial WHERE project_id = %s) as material_count
            """
            result = self.db.execute_sql(check_sql, [project_id, project_id, project_id])

            if result and (result[0].get('donation_count', 0) > 0 or
                           result[0].get('distribution_count', 0) > 0):
                raise ValueError("项目已有捐赠或发放记录，无法删除")

            # 删除项目的物资配置
            delete_materials_sql = "DELETE FROM ProjectMaterial WHERE project_id = %s"
            self.db.execute_sql(delete_materials_sql, [project_id], fetch=False)

            # 删除项目
            sql = "DELETE FROM Project WHERE project_id = %s"
            affected_rows = self.db.execute_sql(sql, [project_id], fetch=False)
            return affected_rows > 0
        except Exception as e:
            logger.error(f"删除项目失败: {e}")
            raise

    # ============= 库存管理 =============

    def add_material(self, project_id, material_id, target_quantity):
        """向项目中加入所需物资(含目标值)"""
        try:
            # 检查项目和物资是否存在
            project = self.get_project(project_id)
            if not project:
                raise ValueError("项目不存在")

            # 检查物资是否存在
            check_material_sql = "SELECT material_id FROM Material WHERE material_id = %s"
            material_result = self.db.execute_sql(check_material_sql, [material_id])
            if not material_result:
                raise ValueError("物资不存在")

            # 检查是否已添加过该物资
            check_existing_sql = """
                SELECT COUNT(*) as count FROM ProjectMaterial 
                WHERE project_id = %s AND material_id = %s
            """
            existing_result = self.db.execute_sql(check_existing_sql, [project_id, material_id])
            if existing_result and existing_result[0].get('count', 0) > 0:
                raise ValueError("该物资已添加到项目中")

            # 添加物资到项目
            sql = """
                INSERT INTO ProjectMaterial (project_id, material_id, target_quantity)
                VALUES (%s, %s, %s)
            """
            result = self.db.execute_sql(sql, [project_id, material_id, target_quantity], fetch=False)
            return result > 0
        except Exception as e:
            logger.error(f"添加项目物资失败: {e}")
            raise

    def change_project_status(self, project_id, new_status):
        """修改项目状态"""
        try:
            # 验证状态值
            valid_statuses = ['未开始', '募捐中', '发放中', '已结束']
            if new_status not in valid_statuses:
                raise ValueError(f"无效的项目状态，必须是: {', '.join(valid_statuses)}")

            # 检查项目是否存在
            project = self.get_project(project_id)
            if not project:
                raise ValueError("项目不存在")

            # 更新项目状态
            sql = "UPDATE Project SET project_status = %s WHERE project_id = %s"
            affected_rows = self.db.execute_sql(sql, [new_status, project_id], fetch=False)
            return affected_rows > 0
        except Exception as e:
            logger.error(f"修改项目状态失败: {e}")
            raise

    def get_project_stock(self, project_id):
        """获取项目库存"""
        try:
            sql = """
                SELECT 
                    pm.project_id,
                    pm.material_id,
                    m.material_name,
                    m.unit,
                    pm.stock_quantity,
                    pm.target_quantity,
                    pm.updated_at,
                    -- 计算完成百分比
                    CASE 
                        WHEN pm.target_quantity > 0 
                        THEN ROUND((pm.stock_quantity / pm.target_quantity) * 100, 2)
                        ELSE 0 
                    END as completion_percent,
                    -- 统计捐赠总数
                    COALESCE(SUM(d.quantity), 0) as total_donated,
                    -- 统计已发放总数
                    COALESCE(SUM(ds.quantity), 0) as total_distributed
                FROM ProjectMaterial pm
                JOIN Material m ON pm.material_id = m.material_id
                LEFT JOIN Donation d ON pm.project_id = d.project_id AND pm.material_id = d.material_id
                LEFT JOIN Distribution ds ON pm.project_id = ds.project_id AND pm.material_id = ds.material_id
                WHERE pm.project_id = %s
                GROUP BY pm.project_id, pm.material_id, m.material_name, m.unit, 
                         pm.stock_quantity, pm.target_quantity, pm.updated_at
                ORDER BY m.material_name
            """
            result = self.db.execute_sql(sql, [project_id])
            return result
        except Exception as e:
            logger.error(f"获取项目库存失败: {e}")
            raise

    def get_stock_by_material(self, project_id, material_id):
        """按物资查看库存"""
        try:
            sql = """
                SELECT 
                    pm.project_id,
                    p.project_name,
                    pm.material_id,
                    m.material_name,
                    m.unit,
                    pm.stock_quantity,
                    pm.target_quantity,
                    pm.updated_at,
                    -- 计算完成百分比
                    CASE 
                        WHEN pm.target_quantity > 0 
                        THEN ROUND((pm.stock_quantity / pm.target_quantity) * 100, 2)
                        ELSE 0 
                    END as completion_percent
                FROM ProjectMaterial pm
                JOIN Project p ON pm.project_id = p.project_id
                JOIN Material m ON pm.material_id = m.material_id
                WHERE pm.project_id = %s AND pm.material_id = %s
            """
            result = self.db.execute_sql(sql, [project_id, material_id])
            return result[0] if result else None
        except Exception as e:
            logger.error(f"获取物资库存失败: {e}")
            raise

    def check_stock_available(self, project_id, material_id, quantity):
        """检查库存是否充足"""
        try:
            stock_info = self.get_stock_by_material(project_id, material_id)
            if not stock_info:
                return False, 0

            current_stock = stock_info.get('stock_quantity', 0)
            return current_stock >= quantity, current_stock
        except Exception as e:
            logger.error(f"检查库存失败: {e}")
            return False, 0

    # ============= 发放业务 =============

    def distribute_material(self, project_id, beneficiary_id, material_id, quantity, description=None):
        """
        向受助者发放物资
        返回: {'success': True/False, 'distribution_id': xxx, 'message': 'xxx'}
        """
        try:
            print(f"=== 开始发放物资 ===")
            print(
                f"参数: project_id={project_id}, beneficiary_id={beneficiary_id}, material_id={material_id}, quantity={quantity}")

            # 1. 检查项目状态是否为发放中
            print("1. 检查项目状态...")
            project = self.get_project(project_id)
            if not project or project.get('project_status') != '发放中':
                return {'success': False, 'error': '项目状态不允许发放'}

            # 2. 检查库存是否充足
            print("2. 检查库存...")
            is_available, current_stock = self.check_stock_available(project_id, material_id, quantity)
            if not is_available:
                return {
                    'success': False,
                    'error': f'库存不足，当前库存: {current_stock}，需要: {quantity}'
                }

            # 3. 创建发放记录
            print("3. 创建发放记录...")
            distribution_sql = """
                INSERT INTO Distribution (
                    distribution_time, project_id, beneficiary_id, material_id, quantity
                ) VALUES (NOW(), %s, %s, %s, %s)
            """

            distribution_id = self.db.execute_sql(
                distribution_sql,
                [project_id, beneficiary_id, material_id, quantity],
                fetch=False
            )

            print(f"发放ID（直接返回的整数）: {distribution_id}, 类型: {type(distribution_id)}")

            # distribution_id 现在已经是整数，不需要 .get()
            if not distribution_id:
                return {'success': False, 'error': '创建发放记录失败'}

            # 4. 更新库存（减少）
            print("4. 更新库存...")
            update_stock_sql = """
                UPDATE ProjectMaterial 
                SET stock_quantity = stock_quantity - %s,
                    updated_at = NOW()
                WHERE project_id = %s AND material_id = %s
            """

            update_result = self.db.execute_sql(
                update_stock_sql,
                [quantity, project_id, material_id],
                fetch=False
            )
            print(f"库存更新结果（影响行数）: {update_result}")

            # 5. 尝试关联捐赠来源
            print("5. 关联捐赠来源...")
            link_result = self._link_donation_to_distribution(project_id, material_id, quantity, distribution_id)
            print(f"关联结果: {link_result}")

            # 6. 验证库存更新
            print("6. 验证库存...")
            verify_sql = """
                SELECT stock_quantity FROM ProjectMaterial 
                WHERE project_id = %s AND material_id = %s
            """
            verify_result = self.db.execute_sql(verify_sql, [project_id, material_id])
            print(f"库存验证结果: {verify_result}")

            print("7. 发放完成!")

            # 根据关联结果构建不同的消息
            if link_result.get('success'):
                message = f'成功发放 {quantity} 单位物资给受助者，并已关联到捐赠记录'
            else:
                linked_qty = link_result.get('linked_quantity', 0)
                if linked_qty > 0:
                    message = f'成功发放 {quantity} 单位物资给受助者，部分关联到捐赠记录（{linked_qty}/{quantity}）'
                else:
                    message = f'成功发放 {quantity} 单位物资给受助者，但未能关联到捐赠记录'

            return {
                'success': True,
                'distribution_id': distribution_id,
                'message': message,
                'link_success': link_result.get('success', False),
                'link_message': link_result.get('error', '') if not link_result.get('success') else ''
            }

        except Exception as e:
            print(f"发放物资异常: {e}")
            import traceback
            traceback.print_exc()
            logger.error(f"发放物资失败: {e}")
            return {'success': False, 'error': str(e)}

    def _link_donation_to_distribution(self, project_id, material_id, quantity, distribution_id):
        """
        关联捐赠记录到发放记录
        """
        try:
            print(f"=== 关联捐赠到发放 ===")
            print(
                f"参数: project_id={project_id}, material_id={material_id}, quantity={quantity}, distribution_id={distribution_id}")

            # 查找可用的捐赠记录（先进先出）
            find_donation_sql = """
                SELECT 
                    d.donation_id,
                    d.quantity as total_quantity,
                    (SELECT COALESCE(SUM(dd2.linked_quantity), 0) 
                     FROM DonationDistribution dd2 
                     WHERE dd2.donation_id = d.donation_id) as already_linked
                FROM Donation d
                WHERE d.project_id = %s
                  AND d.material_id = %s
                  AND d.status IN ('待发放', '部分发放')
                ORDER BY d.donation_time ASC
            """

            donations = self.db.execute_sql(find_donation_sql, [project_id, material_id])
            print(f"找到的捐赠记录: {donations}")

            if not donations:
                print("没有找到可用的捐赠记录")
                return {'success': False, 'error': '没有找到可用的捐赠记录'}

            remaining_quantity = quantity
            linked_records = []

            for donation in donations:
                if remaining_quantity <= 0:
                    break

                donation_id = donation.get('donation_id')
                total_quantity = float(donation.get('total_quantity'))
                already_linked = float(donation.get('already_linked', 0))
                available_qty = total_quantity - already_linked

                print(f"捐赠记录 {donation_id}: 总量={total_quantity}, 已关联={already_linked}, 可用={available_qty}")

                if available_qty <= 0:
                    continue

                # 计算本次使用数量
                use_qty = min(available_qty, remaining_quantity)

                # 创建关联记录 - 根据实际表结构
                link_sql = """
                    INSERT INTO DonationDistribution (
                        donation_id, distribution_id,linked_quantity
                    ) VALUES (%s, %s, %s)
                """

                link_result = self.db.execute_sql(
                    link_sql,
                    [donation_id, distribution_id, use_qty],
                    fetch=False
                )
                print(f"创建关联记录结果: {link_result}")

                # 更新捐赠记录状态
                new_linked_total = already_linked + use_qty
                new_status = '已发放' if new_linked_total >= total_quantity else '部分发放'

                update_donation_sql = """
                    UPDATE Donation 
                    SET status = %s
                    WHERE donation_id = %s
                """
                update_result = self.db.execute_sql(
                    update_donation_sql,
                    [new_status, donation_id],
                    fetch=False
                )
                print(f"更新捐赠记录状态为 '{new_status}': {update_result}")

                linked_records.append({
                    'donation_id': donation_id,
                    'linked_quantity': use_qty,
                    'new_status': new_status
                })

                remaining_quantity -= use_qty

            print(f"关联完成: 共关联 {quantity - remaining_quantity}/{quantity} 单位")

            if remaining_quantity > 0:
                print(f"警告: 未能完全关联，剩余 {remaining_quantity} 单位")
                return {
                    'success': False,
                    'error': f'未能完全关联，剩余 {remaining_quantity} 单位',
                    'linked_records': linked_records,
                    'linked_quantity': quantity - remaining_quantity
                }

            return {
                'success': True,
                'linked_quantity': quantity,
                'linked_records': linked_records
            }

        except Exception as e:
            print(f"关联捐赠失败: {e}")
            import traceback
            traceback.print_exc()
            return {'success': False, 'error': str(e)}

    def get_donation_history(self, project_id=None, donor_id=None, status=None,
                             start_date=None, end_date=None, page=1, page_size=20):
        """获取捐赠记录"""
        try:
            where_conditions = []
            params = []

            if project_id:
                where_conditions.append("don.project_id = %s")
                params.append(project_id)

            if donor_id:
                where_conditions.append("don.donor_id = %s")
                params.append(donor_id)

            if status:
                where_conditions.append("don.status = %s")
                params.append(status)

            if start_date:
                where_conditions.append("DATE(don.donation_time) >= %s")
                params.append(start_date)

            if end_date:
                where_conditions.append("DATE(don.donation_time) <= %s")
                params.append(end_date)

            where_clause = "WHERE " + " AND ".join(where_conditions) if where_conditions else ""

            sql = f"""
                SELECT 
                    don.donation_id,
                    don.donation_time,
                    don.donor_id,
                    dor.donor_name,
                    dor.is_anonymous,
                    dor.donor_contact,  -- 修正：根据表定义是 donor_contact，不是 phone 和 email
                    don.project_id,
                    p.project_name,
                    p.project_status,
                    don.material_id,
                    m.material_name,
                    m.unit,
                    -- 注意：Material 表没有 category 字段，需要删除
                    don.quantity,
                    don.batch_number,
                    don.status,
                    don.created_at,
                    -- 发放信息
                    COALESCE(SUM(dd.linked_quantity), 0) as distributed_quantity,
                    don.quantity - COALESCE(SUM(dd.linked_quantity), 0) as remaining_quantity,
                    -- 计算发放进度
                    CASE 
                        WHEN don.quantity > 0 
                        THEN ROUND((COALESCE(SUM(dd.linked_quantity), 0) / don.quantity) * 100, 2)
                        ELSE 0 
                    END as distribution_percent,
                    -- 统计发放记录
                    COUNT(DISTINCT ds.distribution_id) as distribution_count,
                    -- 受助者信息（如果有发放）
                    GROUP_CONCAT(DISTINCT b.beneficiary_name) as beneficiary_names
                FROM Donation don
                LEFT JOIN Donor dor ON don.donor_id = dor.donor_id
                LEFT JOIN Project p ON don.project_id = p.project_id
                LEFT JOIN Material m ON don.material_id = m.material_id
                LEFT JOIN DonationDistribution dd ON don.donation_id = dd.donation_id
                LEFT JOIN Distribution ds ON dd.distribution_id = ds.distribution_id
                LEFT JOIN Beneficiary b ON ds.beneficiary_id = b.beneficiary_id
                {where_clause}
                GROUP BY don.donation_id, don.donation_time, don.donor_id, dor.donor_name, 
                         dor.is_anonymous, dor.donor_contact, don.project_id, p.project_name, 
                         p.project_status, don.material_id, m.material_name, m.unit,
                         don.quantity, don.batch_number, don.status, don.created_at
                ORDER BY don.donation_time DESC
                LIMIT %s OFFSET %s
            """
            params.extend([page_size, (page - 1) * page_size])

            return self.db.execute_sql(sql, params)
        except Exception as e:
            logger.error(f"获取捐赠记录失败: {e}")
            raise

    def get_distribution_history(self, project_id=None, page=1, page_size=20):
        """获取发放记录"""
        try:
            where_conditions = []
            params = []

            if project_id:
                where_conditions.append("d.project_id = %s")
                params.append(project_id)

            where_clause = "WHERE " + " AND ".join(where_conditions) if where_conditions else ""

            sql = f"""
                SELECT 
                    d.distribution_id,
                    d.distribution_time,
                    d.project_id,
                    p.project_name,
                    d.beneficiary_id,
                    b.beneficiary_name,
                    b.beneficiary_region,
                    d.material_id,
                    m.material_name,
                    m.unit,
                    d.quantity,
                    d.created_at,
                    -- 捐赠者信息
                    GROUP_CONCAT(DISTINCT dor.donor_name) as donor_names,
                    COUNT(DISTINCT dd.donation_id) as donation_count
                FROM Distribution d
                JOIN Project p ON d.project_id = p.project_id
                JOIN Beneficiary b ON d.beneficiary_id = b.beneficiary_id
                JOIN Material m ON d.material_id = m.material_id
                LEFT JOIN DonationDistribution dd ON d.distribution_id = dd.distribution_id
                LEFT JOIN Donation don ON dd.donation_id = don.donation_id
                LEFT JOIN Donor dor ON don.donor_id = dor.donor_id
                {where_clause}
                GROUP BY d.distribution_id, d.distribution_time, d.project_id, p.project_name,
                         d.beneficiary_id, b.beneficiary_name, b.beneficiary_region,
                         d.material_id, m.material_name, m.unit, d.quantity, d.created_at
                ORDER BY d.distribution_time DESC
                LIMIT %s OFFSET %s
            """
            params.extend([page_size, (page - 1) * page_size])

            return self.db.execute_sql(sql, params)
        except Exception as e:
            logger.error(f"获取发放记录失败: {e}")
            raise

    def get_project_stats(self, project_id):
        """项目统计（发放量、受助人数等）"""
        try:
            # 1. 获取项目基本信息
            project_sql = """
                SELECT 
                    project_id,
                    project_name,
                    project_status,
                    project_description,
                    created_at
                FROM Project
                WHERE project_id = %s
            """
            project_info = self.db.execute_sql(project_sql, [project_id])

            if not project_info:
                return None

            result = project_info[0]

            # 2. 获取物资统计
            material_sql = """
                SELECT 
                    COUNT(DISTINCT material_id) as material_count,
                    COALESCE(SUM(target_quantity), 0) as total_target,
                    COALESCE(SUM(stock_quantity), 0) as total_stock,
                    ROUND(
                        CASE 
                            WHEN SUM(target_quantity) > 0 
                            THEN (SUM(stock_quantity) / SUM(target_quantity)) * 100 
                            ELSE 0 
                        END, 2
                    ) as overall_completion_percent
                FROM ProjectMaterial
                WHERE project_id = %s
            """
            material_stats = self.db.execute_sql(material_sql, [project_id])
            if material_stats:
                result.update(material_stats[0])

            # 3. 获取捐赠统计
            donation_sql = """
                SELECT 
                    COUNT(DISTINCT donation_id) as donation_count,
                    COUNT(DISTINCT donor_id) as donor_count,
                    COALESCE(SUM(quantity), 0) as total_donated,
                    MIN(donation_time) as first_donation,
                    MAX(donation_time) as last_donation
                FROM Donation
                WHERE project_id = %s
            """
            donation_stats = self.db.execute_sql(donation_sql, [project_id])
            if donation_stats:
                result.update(donation_stats[0])

            # 4. 获取发放统计
            distribution_sql = """
                SELECT 
                    COUNT(DISTINCT distribution_id) as distribution_count,
                    COUNT(DISTINCT beneficiary_id) as beneficiary_count,
                    COALESCE(SUM(quantity), 0) as total_distributed,
                    MIN(distribution_time) as first_distribution,
                    MAX(distribution_time) as last_distribution
                FROM Distribution
                WHERE project_id = %s
            """
            distribution_stats = self.db.execute_sql(distribution_sql, [project_id])
            if distribution_stats:
                result.update(distribution_stats[0])

            # 5. 计算其他衍生指标
            result['remaining_stock'] = result.get('total_stock', 0) - result.get('total_distributed', 0)

            if result.get('total_donated', 0) > 0:
                result['distribution_rate'] = round(
                    (result.get('total_distributed', 0) / result.get('total_donated', 0)) * 100, 2
                )
            else:
                result['distribution_rate'] = 0

            # 6. 处理可能的None值
            for key in ['material_count', 'total_target', 'total_stock', 'overall_completion_percent',
                        'donation_count', 'donor_count', 'total_donated', 'first_donation', 'last_donation',
                        'distribution_count', 'beneficiary_count', 'total_distributed', 'first_distribution',
                        'last_distribution', 'remaining_stock', 'distribution_rate']:
                if key not in result or result[key] is None:
                    result[key] = 0 if 'count' in key or 'total' in key or 'percent' in key or 'rate' in key else None

            return result

        except Exception as e:
            logger.error(f"获取项目统计失败: {e}")
            raise

    def get_distribution_flow(self, distribution_id):
        """发放物资追溯（来自哪些捐赠）"""
        try:
            # 1. 获取发放基本信息
            distribution_sql = """
                SELECT 
                    d.distribution_id,
                    d.distribution_time,
                    d.quantity as distributed_quantity,
                    p.project_id,
                    p.project_name,
                    b.beneficiary_name,
                    m.material_name,
                    m.unit
                FROM Distribution d
                JOIN Project p ON d.project_id = p.project_id
                JOIN Beneficiary b ON d.beneficiary_id = b.beneficiary_id
                JOIN Material m ON d.material_id = m.material_id
                WHERE d.distribution_id = %s
            """
            distribution_result = self.db.execute_sql(distribution_sql, [distribution_id])

            if not distribution_result:
                return {'success': False, 'error': '发放记录不存在'}

            distribution_info = distribution_result[0]

            # 2. 获取捐赠来源
            donation_sql = """
                SELECT 
                    dd.linked_quantity,
                    don.donation_id,
                    don.donation_time,
                    don.quantity as donated_quantity,
                    dor.donor_name,
                    dor.is_anonymous,
                    don.status as donation_status
                FROM DonationDistribution dd
                JOIN Donation don ON dd.donation_id = don.donation_id
                JOIN Donor dor ON don.donor_id = dor.donor_id
                WHERE dd.distribution_id = %s
                ORDER BY don.donation_time
            """
            donation_sources = self.db.execute_sql(donation_sql, [distribution_id])

            return {
                'success': True,
                'distribution_info': distribution_info,
                'donation_sources': donation_sources,
                'has_sources': len(donation_sources) > 0
            }

        except Exception as e:
            logger.error(f"获取发放流向失败: {e}")
            return {'success': False, 'error': str(e)}

    # ============= 辅助方法 =============

    def get_project_materials(self, project_id):
        """获取项目配置的物资列表"""
        try:
            sql = """
                SELECT 
                    m.material_id,
                    m.material_name,
                    m.unit,
                    pm.target_quantity
                FROM ProjectMaterial pm
                JOIN Material m ON pm.material_id = m.material_id
                WHERE pm.project_id = %s
                ORDER BY m.material_name
            """
            return self.db.execute_sql(sql, [project_id])
        except Exception as e:
            logger.error(f"获取项目物资列表失败: {e}")
            return []
