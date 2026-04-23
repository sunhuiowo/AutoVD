"""
OpenAI API 测试套件
测试 OpenAI 各种模型的功能
"""

import argparse
from openai import OpenAI


# API 配置
API_KEY = "sk-tuGDTIA05lCaOlxFqznsSs40dNYLEPMEWfFo2D84qTyWgYb4"  # 替换为你的 OpenAI API Key
BASE_URL = "https://newapi2.frontis.top/v1"
MODEL = "gpt-5.3-codex"


def get_client():
    """创建 OpenAI 客户端"""
    return OpenAI(api_key=API_KEY, base_url=BASE_URL)


def test_model_list():
    """测试 1: 模型列表 - 查看可用的模型"""
    client = get_client()

    print("=" * 70)
    print("测试 1: 模型列表")
    print("=" * 70)

    try:
        models = client.models.list()
        print(f"获取到 {len(models.data)} 个模型\n")

        # 显示部分模型
        display_models = [m for m in models.data if any(m.id.startswith(p) for p in ["gpt-4", "gpt-3.5", "o1", "o3"])]
        for m in display_models[:10]:
            print(f"  {m.id}")
        return True
    except Exception as e:
        print(f"❌ 获取模型列表失败: {e}")
        return False


def test_basic_conversation():
    """测试 2: 基础对话"""
    client = get_client()

    print("\n" + "=" * 70)
    print("测试 2: 基础对话")
    print("=" * 70)

    response = client.chat.completions.create(
        model=MODEL,
        max_tokens=100,
        messages=[
            {"role": "user", "content": "请用中文回答：API 测试成功了吗？"}
        ]
    )

    print(f"模型: {response.model}")
    print(f"响应: {response.choices[0].message.content}")
    print(f"Token: input={response.usage.prompt_tokens}, output={response.usage.completion_tokens}")
    return True


def test_system_prompt():
    """测试 3: 系统提示词"""
    client = get_client()

    print("\n" + "=" * 70)
    print("测试 3: 系统提示词")
    print("=" * 70)

    response = client.chat.completions.create(
        model=MODEL,
        max_tokens=150,
        messages=[
            {"role": "system", "content": "你是一个专业的编程助手，用简洁的语言回答问题。"},
            {"role": "user", "content": "什么是 Python？"}
        ]
    )

    print(f"系统提示词: 你是一个专业的编程助手")
    print(f"响应: {response.choices[0].message.content}")
    return True


def test_multi_turn_conversation():
    """测试 4: 多轮对话"""
    client = get_client()

    print("\n" + "=" * 70)
    print("测试 4: 多轮对话")
    print("=" * 70)

    messages = [
        {"role": "user", "content": "我叫 Alice"},
        {"role": "assistant", "content": "你好 Alice！很高兴认识你。"},
        {"role": "user", "content": "你还记得我的名字吗？"}
    ]

    response = client.chat.completions.create(
        model=MODEL,
        max_tokens=100,
        messages=messages
    )

    print(f"对话历史:")
    for msg in messages:
        print(f"  {msg['role']:10s}: {msg['content']}")
    print(f"\n响应: {response.choices[0].message.content}")
    return True


def test_code_generation():
    """测试 5: 代码生成"""
    client = get_client()

    print("\n" + "=" * 70)
    print("测试 5: 代码生成")
    print("=" * 70)

    response = client.chat.completions.create(
        model=MODEL,
        max_tokens=300,
        messages=[
            {
                "role": "user",
                "content": "用 Python 写一个计算斐波那契数列的函数，并添加注释。"
            }
        ]
    )

    print(f"生成的代码:\n{response.choices[0].message.content}")
    return True


def test_streaming():
    """测试 6: 流式输出"""
    client = get_client()

    print("\n" + "=" * 70)
    print("测试 6: 流式输出")
    print("=" * 70)

    stream = client.chat.completions.create(
        model=MODEL,
        max_tokens=100,
        messages=[
            {"role": "user", "content": "用三句话介绍北京"}
        ],
        stream=True
    )

    print("响应: ", end="", flush=True)
    for chunk in stream:
        if chunk.choices[0].delta.content:
            print(chunk.choices[0].delta.content, end="", flush=True)
    print()
    return True


def test_json_mode():
    """测试 7: JSON 模式"""
    client = get_client()

    print("\n" + "=" * 70)
    print("测试 7: JSON 模式")
    print("=" * 70)

    response = client.chat.completions.create(
        model=MODEL,
        max_tokens=200,
        messages=[
            {"role": "user", "content": "返回一个 JSON 对象，包含城市名和人口，例如 {\"city\": \"北京\", \"population\": 21540000}"}
        ],
        response_format={"type": "json_object"}
    )

    print(f"JSON 响应: {response.choices[0].message.content}")
    return True


def run_all_tests():
    """运行所有测试"""
    print("\n" + "🚀" * 35)
    print(" OpenAI API 测试套件")
    print("🚀" * 35)
    print(f"\n配置:")
    print(f"  API Key: {API_KEY[:20]}...")
    print(f"  Base URL: {BASE_URL}")
    print(f"  Model: {MODEL}")

    tests = [
        ("模型列表", test_model_list),
        ("基础对话", test_basic_conversation),
        ("系统提示词", test_system_prompt),
        ("多轮对话", test_multi_turn_conversation),
        ("代码生成", test_code_generation),
        ("流式输出", test_streaming),
        ("JSON 模式", test_json_mode),
    ]

    results = {}

    for name, test_func in tests:
        try:
            result = test_func()
            results[name] = "✅ 通过" if result else "❌ 失败"
        except Exception as e:
            results[name] = f"❌ 错误: {type(e).__name__}"
            print(f"\n错误: {e}")

    # 打印测试摘要
    print("\n" + "=" * 70)
    print("测试摘要")
    print("=" * 70)

    for name, result in results.items():
        print(f"{name:15s}: {result}")

    passed = sum(1 for r in results.values() if "✅" in r)
    total = len(results)
    print(f"\n总计: {passed}/{total} 通过")

    return passed == total


def main():
    """主函数"""
    global API_KEY, MODEL

    parser = argparse.ArgumentParser(description="OpenAI API 测试套件")
    parser.add_argument(
        "--test",
        choices=["list", "basic", "system", "multi", "code", "stream", "json", "all"],
        default="all",
        help="指定要运行的测试"
    )
    parser.add_argument(
        "--api-key",
        help="OpenAI API Key"
    )
    parser.add_argument(
        "--model",
        help="使用的模型"
    )

    args = parser.parse_args()

    # 更新配置（只在命令行参数指定时才覆盖）
    if args.api_key:
        API_KEY = args.api_key
    if args.model:
        MODEL = args.model

    if args.test == "list":
        test_model_list()
    elif args.test == "basic":
        test_basic_conversation()
    elif args.test == "system":
        test_system_prompt()
    elif args.test == "multi":
        test_multi_turn_conversation()
    elif args.test == "code":
        test_code_generation()
    elif args.test == "stream":
        test_streaming()
    elif args.test == "json":
        test_json_mode()
    else:
        success = run_all_tests()
        exit(0 if success else 1)


if __name__ == "__main__":
    main()
