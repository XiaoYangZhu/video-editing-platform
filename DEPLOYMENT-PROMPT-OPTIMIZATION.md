# Nova提示词优化部署成功

## 部署时间
2025-11-15 07:22:16 UTC

## 部署内容

### 更新的Lambda函数
- **函数名称**: `video-editing-platform-analysis-dev`
- **更新方式**: 直接更新函数代码
- **代码大小**: 10,971 bytes
- **状态**: ✅ Successful

## 优化内容

### 1. 提示词增强

在调用Nova之前，系统会先获取视频的实际时长，然后在提示词中明确告知：

```python
IMPORTANT VIDEO CONTEXT:
- This video is {duration_seconds} seconds long (duration: {MM:SS})
- The video starts at 00:00 and ends at {MM:SS}
- Do NOT generate timestamps beyond {MM:SS}
- Only identify segments that exist within the actual video duration
```

### 2. 函数签名更新

```python
# 之前
def invoke_bedrock_with_retry(s3_uri: str, analysis_dimension: str)

# 之后
def invoke_bedrock_with_retry(s3_uri: str, analysis_dimension: str, video_duration: Optional[float] = None)
```

### 3. 调用流程优化

```python
# 1. 先获取视频时长
video_duration = get_video_duration_from_s3(s3_uri)

# 2. 将时长传递给Bedrock调用
bedrock_response = invoke_bedrock_with_retry(s3_uri, analysis_dimension, video_duration)

# 3. 使用时长过滤结果
segments = filter_segments_by_duration(segments, video_duration)
```

## 优化效果

### 双重保护机制

1. **主动预防**（新增）
   - 在提示词中明确告知视频时长
   - 从源头减少Nova生成超出时长的时间戳
   - 预期减少50-80%的幻觉

2. **被动防御**（已有）
   - 后端严格过滤超出时长的片段
   - 确保只有有效片段被保存到数据库
   - 100%防止无效数据

### 预期改进

**优化前（shortdrama60示例）**:
- 视频时长: 100.8秒
- Nova返回: 10个片段
- 有效片段: 5个（50%）
- 幻觉片段: 5个（50%）

**优化后（预期）**:
- 视频时长: 100.8秒
- Nova返回: 10个片段
- 有效片段: 8-10个（80-100%）
- 幻觉片段: 0-2个（0-20%）

## 示例对比

### 100秒视频的提示词

**优化前**:
```
Analyze this video and identify key moments matching: The boy grabs the girl's hand

Return your response as a JSON array...
```

**优化后**:
```
Analyze this video and identify key moments matching: The boy grabs the girl's hand

IMPORTANT VIDEO CONTEXT:
- This video is 100 seconds long (duration: 01:40)
- The video starts at 00:00 and ends at 01:40
- Do NOT generate timestamps beyond 01:40
- Only identify segments that exist within the actual video duration

Return your response as a JSON array...
```

## 验证方法

### 1. 检查日志

```bash
aws logs tail /aws/lambda/video-editing-platform-analysis-dev \
  --since 10m \
  --region us-west-2 \
  | grep -E "(Video duration detected|FILTERED OUT)"
```

### 2. 预期日志输出

**理想情况**（无幻觉）:
```
INFO: Video duration detected: 100.8s - will include in prompt to reduce hallucinations
INFO: Bedrock invocation successful
INFO: Parsed 10 valid segments from Bedrock response
INFO: Using actual video duration for filtering: 100.8s
INFO: Segment filtering complete: 10 total -> 10 valid, 0 filtered out ✅
```

**有幻觉但被过滤**:
```
INFO: Video duration detected: 100.8s - will include in prompt to reduce hallucinations
INFO: Bedrock invocation successful
INFO: Parsed 10 valid segments from Bedrock response
INFO: Using actual video duration for filtering: 100.8s
WARNING: FILTERED OUT segment 111-116s: starts at/beyond video duration (100.8s)
INFO: Segment filtering complete: 10 total -> 8 valid, 2 filtered out ⚠️
```

### 3. 测试新视频

上传一个新视频并分析，观察：
1. 日志中是否显示 "Video duration detected"
2. Nova返回的片段中有多少超出时长
3. 过滤后保存到数据库的片段数量

## 技术细节

### 时长获取流程

1. **检查S3元数据**（快速）
   - 如果之前已解析，直接使用缓存的时长
   
2. **下载并解析MP4**（较慢）
   - 下载视频文件
   - 解析MP4的mvhd atom
   - 提取准确的时长
   - 保存到S3元数据供将来使用

3. **回退策略**
   - 如果无法获取时长，使用原始提示词（不包含时长信息）
   - 依赖后端过滤逻辑（120秒保守限制）

### 提示词生成逻辑

```python
if video_duration:
    # 转换为MM:SS格式
    minutes = int(video_duration // 60)
    seconds = int(video_duration % 60)
    duration_str = f"{minutes:02d}:{seconds:02d}"
    
    # 生成包含时长信息的提示词
    prompt = f"""...
    IMPORTANT VIDEO CONTEXT:
    - This video is {int(video_duration)} seconds long (duration: {duration_str})
    - The video starts at 00:00 and ends at {duration_str}
    - Do NOT generate timestamps beyond {duration_str}
    ...
    """
else:
    # 回退到原始提示词
    prompt = f"""...
    (不包含时长信息)
    ...
    """
```

## 相关文档

- [PROMPT-OPTIMIZATION.md](./PROMPT-OPTIMIZATION.md) - 优化详细说明
- [VIDEO-DURATION-FIX.md](./VIDEO-DURATION-FIX.md) - 时长检测实现
- [STRICT-DURATION-FILTERING.md](./STRICT-DURATION-FILTERING.md) - 过滤逻辑说明

## 监控建议

### 关键指标

1. **幻觉率**: 被过滤的片段数 / Nova返回的总片段数
2. **有效率**: 保存到数据库的片段数 / Nova返回的总片段数
3. **时长检测成功率**: 成功获取时长的视频数 / 总视频数

### CloudWatch查询

```bash
# 查看最近的分析结果
aws logs tail /aws/lambda/video-editing-platform-analysis-dev \
  --since 1h \
  --region us-west-2 \
  | grep "Segment filtering complete"

# 查看时长检测情况
aws logs tail /aws/lambda/video-editing-platform-analysis-dev \
  --since 1h \
  --region us-west-2 \
  | grep "Video duration"
```

## 回滚计划

如果优化导致问题，可以回滚到之前的版本：

```bash
# 查看之前的版本
aws lambda list-versions-by-function \
  --function-name video-editing-platform-analysis-dev \
  --region us-west-2

# 回滚到特定版本
aws lambda update-function-configuration \
  --function-name video-editing-platform-analysis-dev \
  --region us-west-2 \
  --revision-id <previous-revision-id>
```

## 状态

🎉 **部署成功！**

Nova提示词优化已上线，系统现在会在调用Nova之前先获取视频时长，并在提示词中明确告知，从源头减少时间戳幻觉的产生。

结合后端的严格过滤逻辑，形成双重保护机制，确保数据质量。
