# Nova提示词优化 - 减少时间戳幻觉

## 优化目标

减少Nova生成超出视频实际时长的时间戳（幻觉），通过在提示词中明确告知视频的实际时长。

## 问题分析

### 之前的问题
Nova在分析视频时，有时会生成超出视频实际时长的时间戳。例如：
- 视频实际时长：100.8秒（1分41秒）
- Nova返回的时间戳：最高到03:16（196秒）
- 幻觉片段：5个（占50%）

### 根本原因
Nova不知道视频的实际时长，只能根据视频内容进行推测，导致可能生成超出范围的时间戳。

## 解决方案

### 1. 提前获取视频时长

在调用Bedrock之前，先下载视频并解析MP4元数据获取准确的时长：

```python
# Get video duration BEFORE invoking Bedrock
video_duration = get_video_duration_from_s3(s3_uri)
if video_duration:
    logger.info(f"Video duration detected: {video_duration}s")
```

### 2. 在提示词中包含时长信息

将视频时长明确告知Nova，帮助其生成准确的时间戳：

```python
if video_duration:
    minutes = int(video_duration // 60)
    seconds = int(video_duration % 60)
    duration_str = f"{minutes:02d}:{seconds:02d}"
    
    prompt = f"""Analyze this video and identify key moments matching: {analysis_dimension}

IMPORTANT VIDEO CONTEXT:
- This video is {int(video_duration)} seconds long (duration: {duration_str})
- The video starts at 00:00 and ends at {duration_str}
- Do NOT generate timestamps beyond {duration_str}
- Only identify segments that exist within the actual video duration

...
"""
```

### 3. 双重保护机制

即使Nova仍然生成超出时长的时间戳，后端的严格过滤逻辑也会将其过滤掉：

```python
# Filter segments by video duration
segments = filter_segments_by_duration(segments, video_duration)
```

## 优化后的提示词

### 有时长信息的提示词（推荐）

```
Analyze this video and identify key moments matching: {analysis_dimension}

IMPORTANT VIDEO CONTEXT:
- This video is {duration_seconds} seconds long (duration: {MM:SS})
- The video starts at 00:00 and ends at {MM:SS}
- Do NOT generate timestamps beyond {MM:SS}
- Only identify segments that exist within the actual video duration

Return your response as a JSON array with the following format:
[
  {
    "start": "MM:SS",
    "end": "MM:SS",
    "description": "Brief description of the segment"
  }
]

CRITICAL INSTRUCTIONS:
- Identify 10-20 key moments that match the criteria
- Each segment should be approximately 5 SECONDS long
- Capture distinct moments or actions that match the criteria
- Timestamps MUST be in MM:SS format where MM=minutes, SS=seconds
- Example: "01:23" means 1 minute and 23 seconds into the video
- Example: "00:45" means 45 seconds into the video
- Timestamps start from 00:00 at the beginning of the video
- ALL timestamps must be between 00:00 and {MM:SS}
- Do NOT use hours in the timestamp (use MM:SS even for videos over 1 hour)
- Ensure start time is before end time
- Each segment should be approximately 5 seconds long (e.g., 00:10 to 00:15)
- Only include segments that clearly match the criteria
- If no segments match, return an empty array []
- Return ONLY the JSON array, no additional text
```

### 无时长信息的提示词（回退）

如果无法获取视频时长，使用原始提示词（不包含时长信息）。

## 代码变更

### 1. 更新函数签名

```python
# 之前
def invoke_bedrock_with_retry(s3_uri: str, analysis_dimension: str) -> Dict[str, Any]:

# 之后
def invoke_bedrock_with_retry(s3_uri: str, analysis_dimension: str, video_duration: Optional[float] = None) -> Dict[str, Any]:
```

### 2. 更新调用方式

```python
# 之前
bedrock_response = invoke_bedrock_with_retry(s3_uri, analysis_dimension)

# 之后
video_duration = get_video_duration_from_s3(s3_uri)
bedrock_response = invoke_bedrock_with_retry(s3_uri, analysis_dimension, video_duration)
```

## 预期效果

### 优化前（shortdrama60示例）
- 视频时长：100.8秒
- Nova返回：10个片段
- 有效片段：5个（50%）
- 幻觉片段：5个（50%）- 需要后端过滤

### 优化后（预期）
- 视频时长：100.8秒
- Nova返回：10个片段
- 有效片段：8-10个（80-100%）
- 幻觉片段：0-2个（0-20%）- 显著减少

### 关键改进
1. **主动预防**：在提示词中明确告知时长，从源头减少幻觉
2. **被动防御**：后端过滤逻辑作为最后一道防线
3. **更好的用户体验**：减少无效的Bedrock调用和处理时间

## 示例对比

### 100秒视频的提示词

**优化前**：
```
Analyze this video and identify key moments matching: The boy grabs the girl's hand
...
```

**优化后**：
```
Analyze this video and identify key moments matching: The boy grabs the girl's hand

IMPORTANT VIDEO CONTEXT:
- This video is 100 seconds long (duration: 01:40)
- The video starts at 00:00 and ends at 01:40
- Do NOT generate timestamps beyond 01:40
- Only identify segments that exist within the actual video duration
...
```

## 部署

优化已包含在analyze Lambda中，部署后自动生效：

```bash
cd video-editing-platform/lambda/analyze
zip -r analyze-function.zip . -x "*.pyc" -x "__pycache__/*"
aws lambda update-function-code \
  --function-name video-editing-platform-analysis-dev \
  --zip-file fileb://analyze-function.zip \
  --region us-west-2
```

## 监控和验证

### 检查日志

```bash
aws logs tail /aws/lambda/video-editing-platform-analysis-dev \
  --since 10m \
  --region us-west-2 \
  | grep -E "(Video duration detected|FILTERED OUT)"
```

### 预期日志输出

```
INFO: Video duration detected: 100.8s - will include in prompt to reduce hallucinations
INFO: Bedrock invocation successful
INFO: Parsed 10 valid segments from Bedrock response
INFO: Using actual video duration for filtering: 100.8s
INFO: Segment filtering complete: 10 total -> 10 valid, 0 filtered out
```

理想情况下，应该看到 `0 filtered out`，说明Nova没有生成超出时长的时间戳。

## 总结

这个优化通过在提示词中明确告知视频时长，帮助Nova生成更准确的时间戳，从源头减少幻觉的产生。结合后端的严格过滤逻辑，形成双重保护机制，确保只有有效的片段被保存到数据库。
