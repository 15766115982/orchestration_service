#!/usr/bin/env python3
"""Mock数据生成脚本，用于生成联调测试数据。

用法:
    python scripts/mock_data.py --metric faithfulness
    python scripts/mock_data.py --metric factual_correctness
    python scripts/mock_data.py --all
    python scripts/mock_data.py --verify
    python scripts/mock_data.py --cleanup
"""

import argparse
import json
import sys
import uuid
from datetime import datetime
from typing import List, Optional

# Add parent directory to path for imports
sys.path.insert(0, "D:/claude/services/scheduler_service")

from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker

# Database configuration (from config.yaml or environment)
DATABASE_URL = "mysql+pymysql://eval_user:eval_pass@localhost:3306/evaluation_db"


# Mock test cases data
MOCK_TEST_CASES = [
    {
        "project_name": "integration-faithfulness",
        "metrics": ["faithfulness"],
        "eval_interval_seconds": 3600,
    },
    {
        "project_name": "integration-factual",
        "metrics": ["factual_correctness"],
        "eval_interval_seconds": 3600,
    },
    {
        "project_name": "integration-multi",
        "metrics": ["faithfulness", "factual_correctness"],
        "eval_interval_seconds": 3600,
    },
]

# Mock source data for faithfulness metric
FAITHFULNESS_TEST_DATA = [
    {
        "user_input": "解释梯度下降算法",
        "output": "梯度下降是一种优化算法，用于最小化损失函数。它通过计算损失函数对参数的梯度，并沿着梯度的反方向更新参数，逐步逼近最优解。",
        "context": {
            "retrieved_contexts": "梯度下降是一种用于最小化损失函数的优化算法，通过迭代更新参数来找到最优解。基本思想是沿着损失函数下降最快的方向（负梯度方向）更新参数。"
        },
    },
    {
        "user_input": "什么是区块链？",
        "output": "区块链是一种分布式数据库技术，通过密码学方法将数据块链接在一起，形成不可篡改的链式结构。",
        "context": {
            "retrieved_contexts": "区块链是一种分布式账本技术，数据以区块形式存储，每个区块包含前一个区块的哈希值，形成链式结构。具有去中心化、不可篡改、透明等特点。"
        },
    },
    {
        "user_input": "简述Python的GIL",
        "output": "GIL（全局解释器锁）是Python解释器中的一个机制，它确保同一时间只有一个线程执行Python字节码。",
        "context": {
            "retrieved_contexts": "Python的全局解释器锁（GIL）是一个互斥锁，保护对Python对象的访问，防止多线程同时执行Python字节码。这意味着即使在多核CPU上，Python线程也无法真正实现并行执行。"
        },
    },
    {
        "user_input": "什么是REST API？",
        "output": "REST API是一种基于HTTP协议的Web服务接口设计风格，使用URL定位资源，使用HTTP方法（GET、POST、PUT、DELETE）操作资源。",
        "context": {
            "retrieved_contexts": "REST（Representational State Transfer）是一种软件架构风格。RESTful API使用HTTP请求来访问和操作资源，资源通过URL标识，操作通过HTTP方法定义。具有无状态、可缓存、统一接口等特点。"
        },
    },
    {
        "user_input": "解释一下Docker容器",
        "output": "Docker容器是一种轻量级的虚拟化技术，它将应用程序及其依赖打包在一起，实现一次构建，到处运行。",
        "context": {
            "retrieved_contexts": "Docker容器是一种操作系统级虚拟化技术，它共享主机操作系统内核，但拥有独立的文件系统、进程空间和网络接口。相比传统虚拟机，容器更轻量、启动更快、资源占用更少。"
        },
    },
]

# Mock source data for factual_correctness metric
FACTUAL_CORRECTNESS_TEST_DATA = [
    {
        "user_input": "国产和进口乙肝疫苗有什么区别？",
        "output": "国产和进口乙肝疫苗在安全性上没有差异，都可以放心使用。",
        "context": {
            "reference": "国产和进口乙肝疫苗在安全性有效性上完全相同，均可放心使用。两者的主要区别在于价格和供应渠道。"
        },
    },
    {
        "user_input": "北京故宫是哪一年建成的？",
        "output": "北京故宫始建于明朝永乐四年（1406年），于永乐十八年（1420年）建成。",
        "context": {
            "reference": "北京故宫始建于明永乐四年（1406年），建成于明永乐十八年（1420年），是明清两代的皇宫，旧称紫禁城。"
        },
    },
    {
        "user_input": "水的沸点是多少度？",
        "output": "在标准大气压下，水的沸点是100摄氏度。",
        "context": {
            "reference": "在标准大气压（1个大气压，101.325 kPa）下，纯水的沸点是100°C（212°F）。沸点会随气压变化，气压越低沸点越低。"
        },
    },
    {
        "user_input": "谁发明了电话？",
        "output": "亚历山大·格拉汉姆·贝尔在1876年发明了电话。",
        "context": {
            "reference": "亚历山大·格拉汉姆·贝尔（Alexander Graham Bell）于1876年3月10日获得了电话的发明专利，并被广泛认为是电话的发明者。"
        },
    },
    {
        "user_input": "人体有多少块骨头？",
        "output": "成年人通常有206块骨头。",
        "context": {
            "reference": "成年人体共有206块骨骼。婴儿出生时约有270块骨头，其中一些会随着成长逐渐融合，最终形成成年人的206块骨头。"
        },
    },
]


def get_db_session():
    """Create a database session."""
    engine = create_engine(DATABASE_URL)
    SessionLocal = sessionmaker(bind=engine)
    return SessionLocal()


def generate_guid() -> str:
    """Generate a unique GUID."""
    return str(uuid.uuid4())


def insert_test_case(session, project_name: str, metrics: List[str], eval_interval: int) -> Optional[int]:
    """Insert a test case and return its ID."""
    try:
        result = session.execute(
            text("""
                INSERT INTO test_cases (project_name, metrics, eval_interval_seconds, created_at)
                VALUES (:project_name, :metrics, :eval_interval, :created_at)
            """),
            {
                "project_name": project_name,
                "metrics": json.dumps(metrics),
                "eval_interval": eval_interval,
                "created_at": datetime.now(),
            }
        )
        session.commit()
        return result.lastrowid
    except Exception as e:
        print(f"Error inserting test case: {e}")
        session.rollback()
        return None


def insert_source_data(
    session,
    test_case_id: int,
    guid: str,
    user_input: str,
    output: str,
    context: dict,
    trace: Optional[dict] = None,
    metadata: Optional[dict] = None,
) -> bool:
    """Insert a source data record."""
    try:
        session.execute(
            text("""
                INSERT INTO source_data
                (guid, test_case_id, user_input, output, context, trace, metadata_, is_evaluated, created_at)
                VALUES
                (:guid, :test_case_id, :user_input, :output, :context, :trace, :metadata, :is_evaluated, :created_at)
            """),
            {
                "guid": guid,
                "test_case_id": test_case_id,
                "user_input": user_input,
                "output": output,
                "context": json.dumps(context) if context else None,
                "trace": json.dumps(trace) if trace else None,
                "metadata": json.dumps(metadata) if metadata else None,
                "is_evaluated": False,
                "created_at": datetime.now(),
            }
        )
        session.commit()
        return True
    except Exception as e:
        print(f"Error inserting source data: {e}")
        session.rollback()
        return False


def generate_faithfulness_data(session) -> int:
    """Generate mock data for faithfulness metric testing."""
    print("Generating faithfulness test data...")

    # Insert test case
    test_case_id = insert_test_case(
        session,
        "integration-faithfulness",
        ["faithfulness"],
        3600
    )

    if not test_case_id:
        print("Failed to insert test case")
        return 0

    print(f"  Created test case with ID: {test_case_id}")

    # Insert source data
    count = 0
    for data in FAITHFULNESS_TEST_DATA:
        guid = generate_guid()
        if insert_source_data(
            session,
            test_case_id,
            guid,
            data["user_input"],
            data["output"],
            data["context"],
        ):
            count += 1

    print(f"  Inserted {count} source data records")
    return count


def generate_factual_correctness_data(session) -> int:
    """Generate mock data for factual_correctness metric testing."""
    print("Generating factual_correctness test data...")

    # Insert test case
    test_case_id = insert_test_case(
        session,
        "integration-factual",
        ["factual_correctness"],
        3600
    )

    if not test_case_id:
        print("Failed to insert test case")
        return 0

    print(f"  Created test case with ID: {test_case_id}")

    # Insert source data
    count = 0
    for data in FACTUAL_CORRECTNESS_TEST_DATA:
        guid = generate_guid()
        if insert_source_data(
            session,
            test_case_id,
            guid,
            data["user_input"],
            data["output"],
            data["context"],
        ):
            count += 1

    print(f"  Inserted {count} source data records")
    return count


def generate_multi_metric_data(session) -> int:
    """Generate mock data for multi-metric testing."""
    print("Generating multi-metric test data...")

    # Insert test case with both metrics
    test_case_id = insert_test_case(
        session,
        "integration-multi",
        ["faithfulness", "factual_correctness"],
        3600
    )

    if not test_case_id:
        print("Failed to insert test case")
        return 0

    print(f"  Created test case with ID: {test_case_id}")

    # Insert source data that works for both metrics
    count = 0
    for data in FACTUAL_CORRECTNESS_TEST_DATA[:3]:  # Use first 3 factual correctness items
        guid = generate_guid()
        # Add retrieved_contexts for faithfulness
        context = data["context"].copy()
        context["retrieved_contexts"] = context.get("reference", "")

        if insert_source_data(
            session,
            test_case_id,
            guid,
            data["user_input"],
            data["output"],
            context,
        ):
            count += 1

    print(f"  Inserted {count} source data records")
    return count


def verify_data(session) -> bool:
    """Verify mock data integrity."""
    print("Verifying mock data integrity...")

    try:
        # Check test cases
        result = session.execute(
            text("SELECT COUNT(*) as count FROM test_cases WHERE project_name LIKE 'integration%'")
        )
        test_case_count = result.fetchone()[0]
        print(f"  Test cases: {test_case_count}")

        # Check source data
        result = session.execute(
            text("""
                SELECT COUNT(*) as count FROM source_data
                WHERE test_case_id IN (SELECT id FROM test_cases WHERE project_name LIKE 'integration%')
            """)
        )
        source_data_count = result.fetchone()[0]
        print(f"  Source data records: {source_data_count}")

        # Check by project
        result = session.execute(
            text("""
                SELECT tc.project_name, COUNT(sd.guid) as count
                FROM test_cases tc
                LEFT JOIN source_data sd ON tc.id = sd.test_case_id
                WHERE tc.project_name LIKE 'integration%'
                GROUP BY tc.project_name
            """)
        )
        print("  Records by project:")
        for row in result:
            print(f"    - {row[0]}: {row[1]} records")

        return test_case_count > 0 and source_data_count > 0
    except Exception as e:
        print(f"Error verifying data: {e}")
        return False


def cleanup_data(session) -> bool:
    """Clean up all mock data."""
    print("Cleaning up mock data...")

    try:
        # Delete source data first (foreign key constraint)
        result = session.execute(
            text("""
                DELETE FROM source_data
                WHERE test_case_id IN (SELECT id FROM test_cases WHERE project_name LIKE 'integration%')
            """)
        )
        source_deleted = result.rowcount
        session.commit()

        # Delete test cases
        result = session.execute(
            text("DELETE FROM test_cases WHERE project_name LIKE 'integration%'")
        )
        test_cases_deleted = result.rowcount
        session.commit()

        # Clean up eval results if they exist
        session.execute(text("DELETE FROM eval_results WHERE task_id LIKE 'integration-%'"))
        session.commit()

        print(f"  Deleted {source_deleted} source data records")
        print(f"  Deleted {test_cases_deleted} test cases")

        return True
    except Exception as e:
        print(f"Error cleaning up data: {e}")
        session.rollback()
        return False


def main():
    parser = argparse.ArgumentParser(description="Generate mock data for integration testing")
    parser.add_argument("--metric", choices=["faithfulness", "factual_correctness"],
                       help="Generate data for specific metric")
    parser.add_argument("--all", action="store_true",
                       help="Generate data for all metrics")
    parser.add_argument("--verify", action="store_true",
                       help="Verify data integrity")
    parser.add_argument("--cleanup", action="store_true",
                       help="Clean up all mock data")

    args = parser.parse_args()

    try:
        session = get_db_session()
    except Exception as e:
        print(f"Failed to connect to database: {e}")
        print("Please ensure MySQL is running and accessible")
        return 1

    try:
        if args.cleanup:
            if cleanup_data(session):
                print("Cleanup completed successfully")
                return 0
            else:
                print("Cleanup failed")
                return 1

        if args.verify:
            if verify_data(session):
                print("Data verification passed")
                return 0
            else:
                print("Data verification failed")
                return 1

        if args.all:
            generate_faithfulness_data(session)
            generate_factual_correctness_data(session)
            generate_multi_metric_data(session)
            verify_data(session)
        elif args.metric == "faithfulness":
            generate_faithfulness_data(session)
        elif args.metric == "factual_correctness":
            generate_factual_correctness_data(session)
        else:
            parser.print_help()
            return 1

        return 0
    finally:
        session.close()


if __name__ == "__main__":
    sys.exit(main())
