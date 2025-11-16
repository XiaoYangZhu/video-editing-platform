# CSS Content-Type 修复

## 问题描述

网站加载时没有CSS样式，页面显示为纯HTML文本。

## 根本原因

S3中的CSS文件的Content-Type被错误地设置为 `text/html` 而不是 `text/css`。浏览器拒绝加载Content-Type不正确的CSS文件，导致样式无法应用。

### 问题诊断

```bash
# 检查CSS文件的Content-Type
curl -I "https://d2ifp4dzknudks.cloudfront.net/static/css/main.836886ff.css"

# 错误的响应：
content-type: text/html  # ❌ 应该是 text/css
```

## 解决方案

### 1. 修复S3文件的Content-Type

使用AWS CLI更新所有文件的Content-Type元数据：

```bash
# 修复CSS文件
aws s3 cp s3://BUCKET/ s3://BUCKET/ \
  --recursive \
  --exclude "*" \
  --include "*.css" \
  --content-type "text/css" \
  --metadata-directive REPLACE

# 修复JS文件
aws s3 cp s3://BUCKET/ s3://BUCKET/ \
  --recursive \
  --exclude "*" \
  --include "*.js" \
  --content-type "application/javascript" \
  --metadata-directive REPLACE
```

### 2. 清除CloudFront缓存

```bash
aws cloudfront create-invalidation \
  --distribution-id DISTRIBUTION_ID \
  --paths "/*"
```

### 3. 使用自动化脚本

我们创建了一个脚本来自动修复所有文件类型：

```bash
bash video-editing-platform/fix-content-types.sh
```

这个脚本会：
- ✅ 修复所有CSS文件的Content-Type为 `text/css`
- ✅ 修复所有JS文件的Content-Type为 `application/javascript`
- ✅ 修复所有HTML文件的Content-Type为 `text/html`
- ✅ 修复所有JSON文件的Content-Type为 `application/json`
- ✅ 自动清除CloudFront缓存

## 文件类型映射

| 文件扩展名 | 正确的Content-Type |
|-----------|-------------------|
| `.css` | `text/css` |
| `.js` | `application/javascript` |
| `.html` | `text/html` |
| `.json` | `application/json` |
| `.css.map` | `application/json` |
| `.js.map` | `application/json` |

## 验证修复

### 1. 检查Content-Type

```bash
curl -I "https://YOUR-CLOUDFRONT-DOMAIN/static/css/main.836886ff.css"
```

应该看到：
```
content-type: text/css  # ✅ 正确
```

### 2. 检查浏览器

1. 清除浏览器缓存（Cmd+Shift+R 或 Ctrl+Shift+R）
2. 刷新页面
3. 打开开发者工具 > Network标签
4. 检查CSS文件的Content-Type应该是 `text/css`
5. 页面应该正确显示样式

## 预防措施

### 更新CDK部署配置

为了防止将来部署时再次出现这个问题，需要在CDK中配置正确的Content-Type：

```typescript
// 在 BucketDeployment 中添加
new s3deploy.BucketDeployment(this, 'FrontendDeployment', {
  sources: [s3deploy.Source.asset('../frontend/build')],
  destinationBucket: frontendBucket,
  distribution: cloudFrontDistribution,
  distributionPaths: ['/*'],
  // 添加Content-Type映射
  contentType: {
    '.css': 'text/css',
    '.js': 'application/javascript',
    '.html': 'text/html',
    '.json': 'application/json',
  },
});
```

## 部署时间线

- **问题发现**: 2025-11-15 07:00 UTC
- **修复应用**: 2025-11-15 07:02 UTC
- **CloudFront缓存清除**: 2025-11-15 07:02 UTC
- **预计生效时间**: 2025-11-15 07:04 UTC（1-2分钟后）

## 状态

✅ **已修复** - 所有文件的Content-Type已更新，CloudFront缓存已清除。

请等待1-2分钟让CloudFront缓存清除完成，然后刷新浏览器查看效果。
