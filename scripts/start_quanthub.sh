#!/bin/bash

# QuantHub 数字货币量化交易平台启动脚本

set -e

# 颜色定义
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# 日志函数
log_info() {
    echo -e "${GREEN}[INFO]${NC} $1"
}

log_warn() {
    echo -e "${YELLOW}[WARN]${NC} $1"
}

log_error() {
    echo -e "${RED}[ERROR]${NC} $1"
}

log_step() {
    echo -e "${BLUE}[STEP]${NC} $1"
}

# 检查环境
check_environment() {
    log_step "检查环境配置..."

    # 检查Python虚拟环境
    if [[ "$VIRTUAL_ENV" == "" ]]; then
        log_error "请先激活Python虚拟环境"
        log_info "运行: source venv/bin/activate"
        exit 1
    fi

    # 检查环境变量文件
    if [[ ! -f ".env" ]]; then
        log_error "缺少 .env 文件"
        log_info "请创建 .env 文件或复制 .env.example"
        exit 1
    fi

    # 检查敏感信息文件
    if [[ ! -f ".env.secrets" ]]; then
        log_error "缺少 .env.secrets 文件"
        log_info "请创建 .env.secrets 文件并配置API密钥"
        exit 1
    fi

    # 检查配置文件
    if [[ ! -f "config/config.yaml" ]]; then
        log_error "缺少 config/config.yaml 文件"
        exit 1
    fi

    # 检查必需的Python包
    python -c "import pandas, numpy, ccxt, sqlalchemy, redis, flask" 2>/dev/null || {
        log_error "缺少必需的Python包，请运行: pip install -r requirements.txt"
        exit 1
    }

    # 加载环境变量
    source .env
    source .env.secrets

    log_info "环境检查完成"
}

# 启动数据库服务
start_database() {
    log_step "启动数据库服务..."

    # 检查Docker是否运行
    if ! docker info >/dev/null 2>&1; then
        log_error "Docker未运行，请启动Docker服务"
        exit 1
    fi

    # 启动PostgreSQL和Redis
    docker-compose up -d postgres redis

    # 等待服务启动
    log_info "等待数据库服务启动..."
    sleep 15

    # 检查PostgreSQL状态
    if docker-compose ps postgres | grep -q "Up"; then
        log_info "✅ PostgreSQL 启动成功"
    else
        log_error "❌ PostgreSQL 启动失败"
        docker-compose logs postgres
        exit 1
    fi

    # 检查Redis状态
    if docker-compose ps redis | grep -q "Up"; then
        log_info "✅ Redis 启动成功"
    else
        log_error "❌ Redis 启动失败"
        docker-compose logs redis
        exit 1
    fi

    log_info "数据库服务启动完成"
}

# 初始化数据库
init_database() {
    log_step "初始化数据库..."

    # 等待数据库完全启动
    sleep 5

    # 检查数据库是否已初始化
    if python -c "
import psycopg2
import os
try:
    from dotenv import load_dotenv
    load_dotenv('.env.secrets')
    conn = psycopg2.connect(
        host=os.getenv('DB_HOST', 'localhost'),
        port=int(os.getenv('DB_PORT', 5432)),
        database=os.getenv('DB_NAME', 'quanthub_crypto'),
        user=os.getenv('DB_USER', 'quanthub_user'),
        password=os.getenv('DB_PASSWORD')
    )
    conn.close()
    print('Database already initialized')
except Exception as e:
    print(f'Database not ready: {e}')
    exit(1)
" 2>/dev/null; then
        log_info "数据库已初始化"
    else
        # 运行数据库初始化脚本
        python scripts/init_database.py

        if [ $? -eq 0 ]; then
            log_info "✅ 数据库初始化完成"
        else
            log_error "❌ 数据库初始化失败"
            exit 1
        fi
    fi
}

# 创建必要的目录
create_directories() {
    log_step "创建必要的目录..."

    mkdir -p logs/{app,trading,system,prediction,risk,execution}
    mkdir -p data/{raw,processed,models,backup,predictions}
    mkdir -p temp

    log_info "目录创建完成"
}

# 启动核心服务
start_services() {
    log_step "启动核心服务..."

    # 停止可能存在的旧进程
    log_info "停止可能存在的旧进程..."
    pkill -f "data_collector.py" 2>/dev/null || true
    pkill -f "prediction_service.py" 2>/dev/null || true
    pkill -f "risk_service.py" 2>/dev/null || true
    pkill -f "execution_service.py" 2>/dev/null || true
    pkill -f "app.py" 2>/dev/null || true

    sleep 2

    # 启动数据收集服务
    log_info "启动数据收集服务..."
    nohup python scripts/data_collector.py > logs/app/data_collector.log 2>&1 &
    DATA_COLLECTOR_PID=$!
    echo $DATA_COLLECTOR_PID > .data_collector.pid
    log_info "数据收集服务 PID: $DATA_COLLECTOR_PID"

    # 等待数据收集服务启动
    sleep 5

    # 启动AI预测服务
    log_info "启动AI预测服务..."
    nohup python scripts/prediction_service.py > logs/prediction/prediction_service.log 2>&1 &
    PREDICTION_SERVICE_PID=$!
    echo $PREDICTION_SERVICE_PID > .prediction_service.pid
    log_info "AI预测服务 PID: $PREDICTION_SERVICE_PID"

    # 启动风险管理服务
    log_info "启动风险管理服务..."
    nohup python scripts/risk_service.py > logs/risk/risk_service.log 2>&1 &
    RISK_SERVICE_PID=$!
    echo $RISK_SERVICE_PID > .risk_service.pid
    log_info "风险管理服务 PID: $RISK_SERVICE_PID"

    # 启动交易执行服务
    log_info "启动交易执行服务..."
    nohup python scripts/execution_service.py > logs/execution/execution_service.log 2>&1 &
    EXECUTION_SERVICE_PID=$!
    echo $EXECUTION_SERVICE_PID > .execution_service.pid
    log_info "交易执行服务 PID: $EXECUTION_SERVICE_PID"

    # 等待服务启动
    sleep 10

    log_info "所有核心服务启动完成"
}

# 启动Web界面
start_webui() {
    log_step "启动Web界面..."

    # 停止可能存在的旧Web服务
    pkill -f "app.py" 2>/dev/null || true
    sleep 2

    # 检查Web界面目录
    if [[ ! -d "web-ui/backend" ]]; then
        log_warn "Web界面目录不存在，跳过Web界面启动"
        return
    fi

    # 启动Web后端
    log_info "启动Web后端服务..."
    cd web-ui/backend
    nohup python app.py > ../../logs/app/web_backend.log 2>&1 &
    BACKEND_PID=$!
    cd ../..
    echo $BACKEND_PID > .web_backend.pid
    log_info "Web后端服务 PID: $BACKEND_PID"

    # 等待Web服务启动
    sleep 5

    log_info "Web界面启动完成"
}

# 等待服务就绪
wait_for_services() {
    log_step "等待服务就绪..."

    local max_attempts=30
    local attempt=1

    while [ $attempt -le $max_attempts ]; do
        if curl -s http://localhost:8000/api/health >/dev/null 2>&1; then
            log_info "✅ 服务已就绪"
            return 0
        fi

        log_info "等待服务启动... ($attempt/$max_attempts)"
        sleep 2
        attempt=$((attempt + 1))
    done

    log_warn "服务启动超时，但继续启动"
}

# 显示启动信息
show_startup_info() {
    log_step "QuantHub 启动完成！"

    echo ""
    echo "🚀 QuantHub 数字货币量化交易平台已启动"
    echo ""
    echo "📊 Web界面: http://localhost:8000"
    echo "🔧 API文档: http://localhost:8000/api/health"
    echo "📈 监控面板: http://localhost:3001 (Grafana)"
    echo ""
    echo "📝 查看日志:"
    echo "   数据收集: tail -f logs/app/data_collector.log"
    echo "   AI预测:   tail -f logs/prediction/prediction_service.log"
    echo "   风控服务: tail -f logs/risk/risk_service.log"
    echo "   执行服务: tail -f logs/execution/execution_service.log"
    echo "   Web界面:   tail -f logs/app/web_backend.log"
    echo ""
    echo "🔧 管理命令:"
    echo "   系统检查: python scripts/system_check.py"
    echo "   停止服务: ./scripts/stop_quanthub.sh"
    echo "   查看状态: ./scripts/status_quanthub.sh"
    echo ""
    echo "⚠️  重要提醒:"
    echo "   - 当前使用测试网环境"
    echo "   - 请确保API密钥配置正确"
    echo "   - 首次启动需要收集历史数据"
    echo ""

    # 运行快速系统检查
    log_info "运行系统健康检查..."
    python scripts/system_check.py
}

# 主函数
main() {
    echo "🚀 启动 QuantHub 数字货币量化交易平台..."
    echo "================================================"

    check_environment
    create_directories
    start_database
    init_database
    start_services
    start_webui
    wait_for_services
    show_startup_info

    log_info "🎉 QuantHub 启动成功！按 Ctrl+C 停止监控"

    # 监控服务状态
    while true; do
        sleep 30
        if ! pgrep -f "data_collector.py" >/dev/null; then
            log_error "数据收集服务异常退出"
            break
        fi
    done
}

# 停止服务函数
stop_services() {
    log_info "停止所有服务..."

    # 停止Python服务
    for service in data_collector prediction_service risk_service execution_service; do
        if [ -f ".$service.pid" ]; then
            local pid=$(cat ".$service.pid")
            if kill -0 "$pid" 2>/dev/null; then
                kill "$pid"
                log_info "停止 $service (PID: $pid)"
            fi
            rm ".$service.pid"
        fi
        # 强制停止可能残留的进程
        pkill -f "$service.py" 2>/dev/null || true
    done

    # 停止Web服务
    if [ -f ".web_backend.pid" ]; then
        local pid=$(cat ".web_backend.pid")
        if kill -0 "$pid" 2>/dev/null; then
            kill "$pid"
            log_info "停止Web后端服务 (PID: $pid)"
        fi
        rm ".web_backend.pid"
    fi
    pkill -f "app.py" 2>/dev/null || true

    # 停止Docker服务
    log_info "停止数据库服务..."
    docker-compose down

    log_info "所有服务已停止"
}

# 信号处理
trap 'log_info "收到停止信号，正在安全关闭..."; stop_services; exit 0' INT TERM

# 显示使用说明
show_usage() {
    echo "用法: $0 [选项]"
    echo ""
    echo "选项:"
    echo "  start     启动所有服务（默认）"
    echo "  stop      停止所有服务"
    echo "  restart   重启所有服务"
    echo "  status    查看服务状态"
    echo "  help      显示帮助信息"
    echo ""
    echo "示例:"
    echo "  $0        # 启动服务"
    echo "  $0 stop   # 停止服务"
    echo "  $0 restart # 重启服务"
}

# 处理命令行参数
case "${1:-start}" in
    start)
        main
        ;;
    stop)
        stop_services
        ;;
    restart)
        stop_services
        sleep 3
        main
        ;;
    status)
        echo "检查服务状态..."
        python scripts/system_check.py
        ;;
    help|--help|-h)
        show_usage
        ;;
    *)
        echo "未知选项: $1"
        show_usage
        exit 1
        ;;
esac