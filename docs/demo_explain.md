# Agent 运行演示说明
## 环境信息
- LLM Model: DeepSeek V4.1 Flash
- API 来源：阿里云百炼API
- 运行方式：本地 Python 直接执行 agent.py（Docker 安装故障，放弃Docker环境，原生Python验证修复逻辑）

## 测试用例
输入存在语法缺陷的Python代码：
```python
def calc_sum(x,y)
    return x + y

运行流程
 
1. 程序接收输入的带Bug代码，发给大模型；

2. 大模型识别语法错误，输出修复后的代码；

3. agent 单独打印修复后的代码用于留档；

4. 向评测侧返回符合项目合约规范的 RepairResult，仅包含  outcome  和  summary  两个字段。
Agent 会判断模型返回代码是否和原代码有改动