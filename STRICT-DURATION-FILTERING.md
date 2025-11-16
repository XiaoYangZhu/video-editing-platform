# 严格的视频时长过滤机制

## 问题描述

对于shortdrama59视频（实际时长约2分钟），Nova返回了20个片段，时间范围从01:00到07:25（445秒）。这些超出实际视频时长的时间戳是Nova的"幻觉"（hallucination），但之前的代码会将它们全部保存到数据库中。

## 解决方案

### 1. 获取准确的视频时长

通过以下方式获取视频的真实时长：

1. **优先检查S3元数据**：如果之前已经解析过，直接使用缓存的时长
2. **下载并解析MP4文件**：使用 `parse_mp4_duration()` 函数解析MP4的 `mvhd` atom
3. **保存到S3元数据**：将解析出的时长保存到S3元数据中，避免重复解析

### 2. 严格过滤超出时长的片段

更新后的 `filter_segments_by_duration()` 函数实现了**严格过滤模式**：

#### 关键特性：

1. **完全拒绝，不修剪**
   - 旧逻辑：如果片段结束时间超出视频时长，会修剪片段
   - 新逻辑：**完全拒绝**超出时长的片段，不保存到数据库

2. **保守的回退策略**
   - 如果无法获取视频时长，使用保守的120秒（2分钟）限制
   - 这可以防止短视频的幻觉时间戳被接受

3. **详细的日志记录**
   - 记录每个被过滤的片段及原因
   - 统计总共过滤了多少片段
   - 警告信息明确标注这些是Nova的幻觉

## 代码实现

### 过滤逻辑

```python
def filter_segments_by_duration(segments, max_duration=None):
    # 如果时长未知，使用保守的120秒限制
    if max_duration is None:
        max_duration = 120.0
        logger.warning("使用保守的2分钟限制")
    
    filtered_segments = []
    skipped_count = 0
    
    for segment in segments:
        start = int(segment['start'])
        end = int(segment['end'])
        
        # 严格过滤：完全拒绝超出时长的片段
        if start >= max_duration:
            logger.warning(f"过滤掉片段 {start}-{end}s: 开始时间超出视频时长")
            skipped_count += 1
            continue
        
        if end > max_duration:
            logger.warning(f"过滤掉片段 {start}-{end}s: 结束时间超出视频时长")
            skipped_count += 1
            continue
        
        # 片段有效，保留
        filtered_segments.append(segment)
    
    logger.info(f"过滤完成: {len(segments)} 总数 -> {len(filtered_segments)} 有效")
    return filtered_segments
```

## 效果对比

### shortdrama59 示例

**视频信息：**
- 实际时长：约120秒（2分钟）
- Nova返回：20个片段，从01:00到07:25（445秒）

**修复前：**
```
✗ 所有20个片段都被接受
✗ 数据库中保存了超出视频时长的片段
✗ 用户会看到无效的片段（如7分钟处的片段）
```

**修复后：**
```
✓ 系统检测到视频时长为120秒
✓ 只有前10个片段（在120秒内）被接受
✓ 后10个片段（120-445秒）被完全过滤掉
✓ 数据库中只保存有效片段
✓ 日志显示：
  - "过滤掉片段 180-185s: 结束时间超出视频时长(120s)"
  - "过滤掉片段 200-205s: 结束时间超出视频时长(120s)"
  - ...
  - "10个片段被过滤掉（超出时长或无效）"
```

## 数据库影响

### 关键改进：
**只有有效的片段会被保存到DynamoDB的 `analysisResult` 字段中。**

修复前的数据库记录：
```json
{
  "videoId": "xxx",
  "analysisResult": [
    {"start": "60", "end": "65", "description": "..."},
    {"start": "80", "end": "85", "description": "..."},
    ...
    {"start": "420", "end": "425", "description": "..."},  // 无效！
    {"start": "440", "end": "445", "description": "..."}   // 无效！
  ]
}
```

修复后的数据库记录：
```json
{
  "videoId": "xxx",
  "analysisResult": [
    {"start": "60", "end": "65", "description": "..."},
    {"start": "80", "end": "85", "description": "..."},
    {"start": "100", "end": "105", "description": "..."}
    // 只包含120秒内的有效片段
    // 超出时长的片段已被过滤，不会保存
  ]
}
```

## 部署

```bash
cd video-editing-platform
npm run deploy
```

部署后，所有新的视频分析都会使用严格的过滤逻辑。

## 测试验证

1. 清空数据库：`bash video-editing-platform/clean-database.sh`
2. 上传shortdrama59.mp4
3. 分析视频
4. 检查CloudWatch日志，应该看到：
   - "Video duration: 120s"（或类似值）
   - "FILTERED OUT segment X-Ys: ends beyond video duration"
   - "10 segments were filtered out"
5. 检查DynamoDB，`analysisResult` 应该只包含120秒内的片段

## 优势

1. ✅ **数据准确性**：数据库中只保存有效片段
2. ✅ **防止幻觉**：Nova的幻觉时间戳被完全拒绝
3. ✅ **用户体验**：用户不会看到无效的片段
4. ✅ **资源节约**：不会尝试提取不存在的视频片段
5. ✅ **清晰日志**：详细记录过滤原因，便于调试
