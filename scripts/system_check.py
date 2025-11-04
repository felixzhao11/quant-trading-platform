#!/usr/bin/env python3
"""
系统健康检查脚本

检查QuantHub所有服务的运行状态
"""

import subprocess
import time
import requests
import psycopg2
import redis
import os
import sys
from datetime import datetime
from dotenv import load_dotenv

# 添加项目路径
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# 颜色输出
class Colors:
    GREEN = '\033[92m'
    YELLOW = '\033[93m'
    RED = '\033[91m'
    BLUE = '\033[94m'
    BOLD = '\033[1m'
    ENDC = '\033[0m'

def colored_print(text, color):
    """打印彩色文本"""
    print(f"{color}{text}{Colors.ENDC}")

def print_header():
    """打印标题"""
    print("\n" + "="*60)
    colored_print("🔍 QuantHub 系统健康检查", Colors.BLUE + Colors.BOLD)
    print("="*60)
    print(f"检查时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print()

def check_service(name, url, process_name=None, timeout=5):
    """检查服务状态"""
    try:
        response = requests.get(url, timeout=timeout)
        if response.status_code == 200:
            colored_print(f"✅ {name}: 运行正常", Colors.GREEN)
            return True, "正常"
        else:
            colored_print(f"❌ {name}: HTTP {response.status_code}", Colors.RED)
            return False, f"HTTP {response.status_code}"
    except requests.exceptions.RequestException:
        if process_name:
            try:
                result = subprocess.run(['pgrep', '-f', process_name],
                                      capture_output=True, text=True, timeout=5)
                if result.returncode == 0:
                    colored_print(f"🟡 {name}: 进程运行但HTTP不可达", Colors.YELLOW)
                    return False, "进程运行但HTTP不可达"
                else:
                    colored_print(f"❌ {name}: 进程未运行", Colors.RED)
                    return False, "进程未运行"
            except subprocess.TimeoutExpired:
                colored_print(f"❌ {name}: 检查超时", Colors.RED)
                return False, "检查超时"
            except Exception as e:
                colored_print(f"❌ {name}: 检查异常 ({str(e)})", Colors.RED)
                return False, f"检查异常: {str(e)}"
        else:
            colored_print(f"❌ {name}: 连接失败", Colors.RED)
            return False, "连接失败"
    except Exception as e:
        colored_print(f"❌ {name}: 未知错误 ({str(e)})", Colors.RED)
        return False, f"未知错误: {str(e)}"

def check_database():
    """检查数据库连接"""
    try:
        # 加载环境变量
        load_dotenv('.env')
        load_dotenv('.env.secrets')

        db_config = {
            'host': os.getenv('DB_HOST', 'localhost'),
            'port': int(os.getenv('DB_PORT', 5432)),
            'database': os.getenv('DB_NAME', 'quanthub_crypto'),
            'user': os.getenv('DB_USER', 'quanthub_user'),
            'password': os.getenv('DB_PASSWORD')
        }

        conn = psycopg2.connect(**db_config)

        with conn.cursor() as cur:
            # 检查连接
            cur.execute("SELECT 1")
            conn.commit()

            # 检查表和数据
            cur.execute("""
                SELECT
                    (SELECT COUNT(*) FROM market_data) as market_data_count,
                    (SELECT COUNT(*) FROM predictions) as predictions_count,
                    (SELECT COUNT(*) FROM orders) as orders_count,
                    (SELECT COUNT(*) FROM risk_metrics) as risk_metrics_count
            """)
            result = cur.fetchone()

        conn.close()

        colored_print("✅ PostgreSQL: 连接正常", Colors.GREEN)
        print(f"   📊 市场数据: {result[0]} 条")
        print(f"   🤖 AI预测: {result[1]} 条")
        print(f"   📋 交易订单: {result[2]} 条")
        print(f"   📈 风险指标: {result[3]} 条")

        return True

    except Exception as e:
        colored_print(f"❌ PostgreSQL: {str(e)}", Colors.RED)
        return False

def check_redis():
    """检查Redis连接"""
    try:
        # 加载环境变量
        load_dotenv('.env')
        load_dotenv('.env.secrets')

        r = redis.Redis(
            host=os.getenv('REDIS_HOST', 'localhost'),
            port=int(os.getenv('REDIS_PORT', 6379)),
            db=int(os.getenv('REDIS_DB', 0)),
            password=os.getenv('REDIS_PASSWORD'),
            decode_responses=True
        )

        # 测试连接
        r.ping()

        # 获取信息
        info = r.info()
        used_memory = int(info['used_memory'])
        connected_clients = int(info['connected_clients'])

        colored_print("✅ Redis: 连接正常", Colors.GREEN)
        print(f"   💾 已用内存: {used_memory / 1024 / 1024:.1f} MB")
        print(f"   👥 连接客户端: {connected_clients}")

        # 检查实时数据
        realtime_keys = r.keys("realtime:*")
        colored_print(f"   📡 实时数据键: {len(realtime_keys)} 个", Colors.GREEN)

        return True

    except Exception as e:
        colored_print(f"❌ Redis: {str(e)}", Colors.RED)
        return False

def check_docker_services():
    """检查Docker服务状态"""
    try:
        result = subprocess.run(['docker-compose', 'ps'],
                              capture_output=True, text=True, timeout=10)

        if result.returncode == 0:
            colored_print("🐳 Docker服务状态:", Colors.BLUE)
            lines = result.stdout.strip().split('\n')

            # 跳过标题行
            for line in lines[2:]:  # 跳过前两行标题
                if line.strip():
                    parts = line.split()
                    if len(parts) >= 2:
                        service_name = parts[0]
                        status = parts[1]

                        if 'Up' in status:
                            colored_print(f"   ✅ {service_name}: {status}", Colors.GREEN)
                        elif 'exited' in status.lower():
                            colored_print(f"   ❌ {service_name}: {status}", Colors.RED)
                        else:
                            colored_print(f"   🟡 {service_name}: {status}", Colors.YELLOW)

            return True
        else:
            colored_print("❌ Docker Compose 命令执行失败", Colors.RED)
            return False

    except subprocess.TimeoutExpired:
        colored_print("❌ Docker Compose 检查超时", Colors.RED)
        return False
    except Exception as e:
        colored_print(f"❌ Docker 服务检查失败: {str(e)}", Colors.RED)
        return False

def check_python_processes():
    """检查Python进程"""
    try:
        colored_print("🐍 Python进程检查:", Colors.BLUE)

        processes = [
            ('数据收集器', 'data_collector.py'),
            ('AI预测服务', 'prediction_service.py'),
            ('风险管理', 'risk_service.py'),
            ('交易执行', 'execution_service.py'),
            ('Web后端', 'app.py')
        ]

        running_count = 0
        for name, process_file in processes:
            try:
                result = subprocess.run(['pgrep', '-f', process_file],
                                      capture_output=True, text=True, timeout=5)
                if result.returncode == 0:
                    pids = result.stdout.strip().split('\n')
                    colored_print(f"   ✅ {name}: {len(pids)} 个进程", Colors.GREEN)
                    running_count += 1
                else:
                    colored_print(f"   ❌ {name}: 未运行", Colors.RED)
            except Exception as e:
                colored_print(f"   ❌ {name}: 检查失败 ({str(e)})", Colors.RED)

        colored_print(f"📊 运行中的Python服务: {running_count}/{len(processes)}",
                     Colors.GREEN if running_count == len(processes) else Colors.RED)

        return running_count == len(processes)

    except Exception as e:
        colored_print(f"❌ Python进程检查失败: {str(e)}", Colors.RED)
        return False

def check_disk_space():
    """检查磁盘空间"""
    try:
        result = subprocess.run(['df', '-h', '.'],
                              capture_output=True, text=True, timeout=5)

        if result.returncode == 0:
            lines = result.stdout.strip().split('\n')
            if len(lines) >= 2:
                parts = lines[1].split()
                if len(parts) >= 5:
                    total = parts[1]
                    used = parts[2]
                    available = parts[3]
                    usage_percent = parts[4]

                    # 检查是否空间不足
                    usage_value = int(usage_percent.rstrip('%'))
                    if usage_value > 90:
                        colored_print(f"💾 磁盘空间: {total} (已用{used}, 剩余{available}) - {usage_percent}", Colors.RED)
                    elif usage_value > 80:
                        colored_print(f"💾 磁盘空间: {total} (已用{used}, 剩余{available}) - {usage_percent}", Colors.YELLOW)
                    else:
                        colored_print(f"💾 磁盘空间: {total} (已用{used}, 剩余{available}) - {usage_percent}", Colors.GREEN)
                    return True

        return False

    except Exception as e:
        colored_print(f"❌ 磁盘空间检查失败: {str(e)}", Colors.RED)
        return False

def check_memory_usage():
    """检查内存使用"""
    try:
        if os.name == 'posix':  # Linux/Unix
            result = subprocess.run(['free', '-h'],
                                  capture_output=True, text=True, timeout=5)

            if result.returncode == 0:
                lines = result.stdout.strip().split('\n')
                if len(lines) >= 2:
                    memory_line = lines[1]
                    parts = memory_line.split()
                    if len(parts) >= 7:
                        total = parts[1]
                        used = parts[2]
                        available = parts[6]

                        colored_print(f"🧠 内存使用: {total} (已用{used}, 剩余{available})", Colors.GREEN)
                        return True

        return False

    except Exception as e:
        colored_print(f"❌ 内存使用检查失败: {str(e)}", Colors.RED)
        return False

def check_file_permissions():
    """检查关键文件权限"""
    try:
        critical_files = [
            '.env',
            '.env.secrets',
            'config/config.yaml',
            'scripts/main.py'
        ]

        colored_print("📁 文件权限检查:", Colors.BLUE)

        all_good = True
        for file_path in critical_files:
            if os.path.exists(file_path):
                readable = os.access(file_path, os.R_OK)
                if readable:
                    colored_print(f"   ✅ {file_path}: 可读", Colors.GREEN)
                else:
                    colored_print(f"   ❌ {file_path}: 不可读", Colors.RED)
                    all_good = False
            else:
                colored_print(f"   ❌ {file_path}: 不存在", Colors.RED)
                all_good = False

        return all_good

    except Exception as e:
        colored_print(f"❌ 文件权限检查失败: {str(e)}", Colors.RED)
        return False

def check_log_files():
    """检查日志文件"""
    try:
        log_dirs = ['logs/app', 'logs/prediction', 'logs/risk', 'logs/execution']

        colored_print("📝 日志文件检查:", Colors.BLUE)

        for log_dir in log_dirs:
            if os.path.exists(log_dir):
                log_files = [f for f in os.listdir(log_dir) if f.endswith('.log')]
                if log_files:
                    total_size = sum(os.path.getsize(os.path.join(log_dir, f)) for f in log_files)
                    size_mb = total_size / 1024 / 1024
                    colored_print(f"   📄 {log_dir}: {len(log_files)} 个文件, {size_mb:.1f} MB", Colors.GREEN)
                else:
                    colored_print(f"   📄 {log_dir}: 无日志文件", Colors.YELLOW)
            else:
                colored_print(f"   📁 {log_dir}: 目录不存在", Colors.YELLOW)

        return True

    except Exception as e:
        colored_print(f"❌ 日志文件检查失败: {str(e)}", Colors.RED)
        return False

def generate_system_report():
    """生成系统报告"""
    try:
        # 收集系统信息
        report = {
            'timestamp': datetime.now().isoformat(),
            'services': {},
            'resources': {},
            'files': {}
        }

        # 服务状态
        services = ['Web界面', '数据收集', 'AI预测', '风险管理', '交易执行']
        for service in services:
            status = "unknown"
            # 这里可以添加更详细的状态检查
            report['services'][service] = status

        # 系统资源
        report['resources']['disk_space'] = "unknown"
        report['resources']['memory'] = "unknown"
        report['resources']['python_processes'] = "unknown"

        # 保存报告
        report_file = f"system_report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
        with open(report_file, 'w') as f:
            json.dump(report, f, indent=2)

        colored_print(f"📊 系统报告已生成: {report_file}", Colors.GREEN)

    except Exception as e:
        colored_print(f"❌ 生成系统报告失败: {str(e)}", Colors.RED)

def main():
    """主函数"""
    print_header()

    # 检查各组件状态
    checks = [
        ("Docker服务", check_docker_services),
        ("Python进程", check_python_processes),
        ("数据库", check_database),
        ("Redis", check_redis),
        ("磁盘空间", check_disk_space),
        ("内存使用", check_memory_usage),
        ("文件权限", check_file_permissions),
        ("日志文件", check_log_files)
    ]

    results = []
    for name, check_func in checks:
        try:
            result = check_func()
            results.append((name, result))
        except Exception as e:
            colored_print(f"❌ {name} 检查异常: {str(e)}", Colors.RED)
            results.append((name, False))

    # 生成总体状态
    print()
    colored_print("📊 系统总体状态:", Colors.BLUE + Colors.BOLD)

    passed = sum(1 for _, result in results if result)
    total = len(results)

    if passed == total:
        colored_print(f"🎉 所有检查通过 ({passed}/{total})", Colors.GREEN + Colors.BOLD)
    elif passed >= total * 0.8:
        colored_print(f"⚠️  大部分检查通过 ({passed}/{total})", Colors.YELLOW + Colors.BOLD)
    else:
        colored_print(f"❌ 多项检查失败 ({passed}/{total})", Colors.RED + Colors.BOLD)

    # 生成报告
    print()
    generate_system_report()

    # 提供访问信息
    if passed >= total * 0.7:
        print()
        colored_print("🌐 访问地址:", Colors.BLUE + Colors.BOLD)
        print("   Web界面: http://localhost:8000")
        print("   API健康检查: http://localhost:8000/api/health")

        if os.path.exists('.env.secrets'):
            try:
                load_dotenv('.env.secrets')
                if os.getenv('GRAFANA_PASSWORD'):
                    print("   Grafana监控: http://localhost:3001 (admin/admin)")
            except:
                pass

    # 提供故障排除建议
    if passed < total:
        print()
        colored_print("🔧 故障排除建议:", Colors.YELLOW + Colors.BOLD)
        print("   1. 查看服务日志: tail -f logs/*.log")
        print("   2. 检查Docker状态: docker-compose ps")
        print("   3. 重启失败服务: ./scripts/start_quanthub.sh restart")
        print("   4. 检查配置文件: cat .env.secrets")

    return passed == total

if __name__ == '__main__':
    success = main()
    sys.exit(0 if success else 1)