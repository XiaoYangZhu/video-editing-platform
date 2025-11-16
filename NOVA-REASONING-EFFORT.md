# Amazon Nova ReasoningEffort 参数配置

## 问题

在使用Amazon Bedrock Converse API调用Nova模型时，`reasoningeffort` 参数不能直接放在 `inferenceConfig` 中，会导致以下错误：

```
Parameter validation failed: 
Unknown parameter in inferenceConfig: "reasoningeffort", 
must be one of: maxTokens, temperature, topP, stopSequences
```

## 解决方案

**重要更新**: 经过测试，`reasoningeffort` 参数在当前的Nova Pro视频分析API中不被支持。尝试添加此参数会导致 `ValidationException` 错误。

### 当前工作的配置方式

```python
response = bedrock_runtime.converse(
    modelId=BEDROCK_MODEL_ID,
    messages=request_body['messages'],
    inferenceConfig=request_body['inferenceConfig']
)
```

### 不支持的配置（会导致错误）

```python
# ❌ 这会导致 ValidationException
response = bedrock_runtime.converse(
    modelId=BEDROCK_MODEL_ID,
    messages=request_body['messages'],
    inferenceConfig=request_body['inferenceConfig'],
    additionalModelRequestFields={
        "inferenceConfig": {
            "video": {
                "reasoningeffort": "low"
            }
        }
    }
)
```

### 参数说明

#### inferenceConfig（标准参数）
这些是Bedrock Converse API的标准参数：
- `maxTokens` - 最大token数
- `temperature` - 温度参数（0-1）
- `topP` - 核采样参数（0-1）
- `stopSequences` - 停止序列（可选）

#### additionalModelRequestFields（模型特定参数）
这是用于传递模型特定参数的字段，对于Nova视频分析：
- `inferenceConfig.video.reasoningeffort` - 推理努力程度
  - 可选值: `"low"`, `"medium"`, `"high"`
  - 默认值: `"medium"`

### ReasoningEffort 值说明

- **`"low"`** - 快速推理，适合简单任务
  - 更快的响应时间
  - 较低的成本
  - 适合明确的视频分析任务

- **`"medium"`** - 平衡推理（默认）
  - 平衡速度和准确性
  - 适合大多数场景

- **`"high"`** - 深度推理
  - 更准确的分析
  - 更长的响应时间
  - 更高的成本
  - 适合复杂的视频理解任务

## 当前配置

**重要**: `reasoningeffort` 参数目前不被Nova Pro视频分析API支持。

我们的系统使用标准的 `inferenceConfig` 参数：
- `maxTokens`: 8192
- `temperature`: 0 (确定性输出)
- `topP`: 1

## 完整示例

```python
# 准备请求体
request_body = {
    "messages": [
        {
            "role": "user",
            "content": [
                {
                    "video": {
                        "format": "mp4",
                        "source": {
                            "s3Location": {
                                "uri": "s3://bucket/video.mp4"
                            }
                        }
                    }
                },
                {
                    "text": "Analyze this video..."
                }
            ]
        }
    ],
    "inferenceConfig": {
        "maxTokens": 8192,
        "temperature": 0,
        "topP": 1
    }
}

# 调用Bedrock API
response = bedrock_runtime.converse(
    modelId='us.amazon.nova-pro-v1:0',
    messages=request_body['messages'],
    inferenceConfig=request_body['inferenceConfig'],
    additionalModelRequestFields={
        "inferenceConfig": {
            "video": {
                "reasoningeffort": "low"  # Nova视频分析特定参数
            }
        }
    }
)
```

## 参考文档

- [Amazon Bedrock Converse API](https://docs.aws.amazon.com/bedrock/latest/APIReference/API_runtime_Converse.html)
- [Amazon Nova Models Documentation](https://docs.aws.amazon.com/bedrock/latest/userguide/nova-models.html)

## 部署信息

- **更新时间**: 2025-11-15 10:00:44 UTC
- **Lambda函数**: `video-editing-platform-analysis-dev`
- **配置**: 标准Converse API（不包含reasoningeffort）

## 注意事项

1. **`reasoningeffort` 参数目前不被Nova Pro视频分析API支持**
2. 尝试添加此参数会导致 `ValidationException: Invalid Input` 错误
3. 使用标准的 `inferenceConfig` 参数即可正常工作
4. 如果将来AWS添加了对此参数的支持，需要参考最新的API文档

## 错误信息

如果尝试使用 `additionalModelRequestFields` 添加 `reasoningeffort`，会收到以下错误：

```
ValidationException: The model returned the following errors: 
Invalid Input: The input does not adhere to the expected standards. 
Please refer to the model user guide and adjust the input before trying again.
```
