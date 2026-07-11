# Shopify Editions Spring ’26 Three.js 持久场景设计

日期：2026-07-11

状态：设计方案已获用户批准，等待书面规格复核

目标项目：`outputs/shopify-editions-spring26-clone/site`

## 1. 背景与决策

当前复刻已经包含 Spring ’26 的完整页面内容、219 篇 `article`、10 个章节、Search、Editions、手机菜单、章节导航和视频弹层。动态视觉仍是替代实现：Hero 使用静态点云 PNG，“Everywhere” 使用 40 个 DOM 字符组成 CSS 3D 字环，10 个章节使用 20 张桌面／手机静态 Cover。

用户已确认采用“单一持久化 Three.js 场景”：Hero 与 10 个章节共用一个固定 Canvas、一个 WebGL Renderer 和一个渲染循环。性能策略为桌面视觉还原优先，手机允许明显降级。

## 2. 目标

1. 使用 Three.js `ShaderMaterial` 渲染 GPU 粒子点云，在 Vertex Shader 中实现低频噪声、形态 Morph 和滚动速度扰动。
2. 使用真实挤出字形构建 3D “Everywhere” 环形文字，不使用 DOM、Canvas 贴图或平面文字环。
3. 将 Hero 与 10 个章节组织成 11 个连续状态；滚动同时驱动粒子、相机、颜色和字环。
4. 桌面保留原站点云的原始有效采样，并统一为可连续 Morph 的绘制基数；手机使用更少粒子、较低 DPR 和较低帧率上限。
5. 保留现有静态图片，作为 WebGL 失败、减少动态效果和上下文丢失时的完整降级方案。
6. 不改变现有 219 篇内容、搜索、链接、锚点、菜单、导航和视频弹层行为。

## 3. 非目标

- 不复制 Shopify 的私有运行时代码或完整 Shader。
- 不引入 React Three Fiber；使用原生 Three.js 控制生命周期和包体。
- 不实现原站 KTX2 纹理数组、Rive、HDR 环境和声音。
- 不重写 `source-main.html`、文章或内容排版。
- 不保证所有桌面设备稳定 60 FPS；桌面视觉保真优先，但设置 Safari 性能底线。
- 本轮不公开部署；公开发布前需要单独确认原站资产与品牌素材授权。

## 4. DOM 合同

异步注入的 `.source-page main` 依次包含 `hero`、`agentic`、`sidekick`、`online`、`retail`、`marketing`、`operations`、`shop-app`、`payments`、`finance`、`developer` 共 11 个 `section`。这些 ID、顺序、`tabindex` 和深链行为保持不变。

Hero 原始 `h1[aria-label="Everywhere"]` 继续保留并承担可访问名称；Three.js Canvas 和 3D 字环均为 `aria-hidden="true"`。

`retail` 的直接子节点结构与其他章节不同，因此滚动测量不得依赖 `section > div:first-of-type`。章节首屏必须通过“包含该章节 `h2` 的直接子节点”识别。

## 5. 总体架构

### 5.1 React 分层

```text
.app-shell
├─ .global-scene                         现有 Hero fallback
├─ HeroRing                              现有 CSS 字环 fallback
├─ EditionsThreeExperience               新固定 Canvas
├─ SiteHeader
├─ .source-page                          原始 HTML，保持不变
├─ .source-footer
├─ SectionNavigator
└─ VideoModal
```

`EditionsThreeExperience` 仅接收 `markupReady` 和 `modalOpen`。它不接管内容、导航或点击事件，也不在每帧触发 React state 更新。

### 5.2 模块边界

```text
src/three/EditionsThreeExperience.jsx
src/three/createEditionsScene.js
src/three/ParticleField.js
src/three/RingText.js
src/three/ScrollDirector.js
src/three/PointCloudAssetRegistry.js
src/three/scenePresets.js
src/three/performanceProfiles.js
src/three/shaders/particles.vert.glsl
src/three/shaders/particles.frag.glsl
src/hooks/useEditionsScrollTimeline.js
src/editionStages.js
scripts/prepare-three-assets.mjs
scripts/lib/decodeMdpc2.mjs
```

- `EditionsThreeExperience.jsx`：Canvas 生命周期、ready/fallback 状态和 StrictMode 清理。
- `createEditionsScene.js`：Renderer、Scene、Camera、RAF、resize、visibility 和 context loss。
- `ParticleField.js`：粒子 Geometry、活动的 from/to Attribute、材质 Uniform 和状态切换。
- `RingText.js`：National2 字形加载、挤出、沿圆环排布和 Geometry 合并。
- `ScrollDirector.js`：将绝对滚动位置映射为相邻状态、Morph、相机和滚动速度。
- `PointCloudAssetRegistry.js`：加载、缓存和切换当前／下一点云，不在每帧分配数组。
- `scenePresets.js`：11 个场景的资产、颜色、噪声、相机和字环参数。
- `performanceProfiles.js`：桌面与手机固定质量档位。
- `useEditionsScrollTimeline.js`：DOM 测量、ResizeObserver、滚动 dirty flag 和首屏识别。
- `editionStages.js`：Hero + 10 个章节的唯一 ID／label／顺序真源；现有导航读取其内容章节切片，Three.js 读取完整 11 状态。
- `prepare-three-assets.mjs`：下载资源、解码 `mdpc-2`、稳定重采样并输出 GPU 友好文件。

只新增运行时依赖 `three`。准备脚本使用固定的 `fonttools[woff]==4.58.5` 将现有 WOFF2 解包为 TTF，再由 `three/addons/loaders/TTFLoader.js` 在 Node 侧生成 typeface JSON；转换工具不进入页面运行时包。运行时从 `three/addons/loaders/FontLoader.js`、`three/addons/geometries/TextGeometry.js` 和 `three/addons/utils/BufferGeometryUtils.js` 导入 Three.js Addons。GLSL 文件使用 Vite 原生 `?raw` 导入，不增加 GLSL 插件。

## 6. Canvas 与页面分层

新 Canvas 使用独立类名 `.three-experience`，不能复用 `.global-scene`；后者在 Hero 离场后会被 `display: none`。

- `.three-experience` 固定全屏，`z-index: 0`、`pointer-events: none`、`aria-hidden="true"`。
- `.source-page` 保持 `z-index: 2`，章节标题、正文和 Hero 导航位于 Canvas 之上。
- Header、章节导航和弹层保持现有更高层级。
- Three.js 状态统一写在 `document.documentElement.dataset.threeState`，值域仅为 `loading`、`ready`、`lost`、`failed`、`reduced`；卸载时删除该属性。
- `loading` 期间静态 Hero 和章节 Cover 始终可见。只有全部 11 个状态已解析为“真实目标或确定性代理”、字体已准备完成、当前绝对滚动状态成功绘制首帧后，才进入 `ready`。
- `ready` 隐藏旧 Hero 点云和 CSS 字环，并让 11 个章节的首屏背景透明。
- 各章节正文层继续保持纯黑背景，Canvas 只在 Hero 和章节首屏舞台可见。

Fallback CSS 必须写在现有 `data-hero-exited` 规则之后：

- 只有 `html[data-three-state="ready"]` 隐藏 `.global-scene`、`.hero-ring-scene` 和章节 Cover。
- `loading`、`lost`、`failed`、`reduced` 均恢复章节原始背景图。
- 非 `ready` 且 `data-hero-exited="false"` 时，以更高 specificity 恢复 Hero PNG 与 CSS 字环；`data-hero-exited="true"` 时继续隐藏 Hero fallback，因为当前视口已离开 Hero。
- context loss 和 reduced-motion 切换只改变该单一状态属性，不维护第二套 ready 布尔值。

Canvas 始终保持同一个 WebGL Context。长正文遮住 Canvas 时允许暂停 RAF，但不能销毁 Renderer；接近下一首屏前恢复并先绘制一帧。

## 7. 点云资产管线

### 7.1 真实资产

原站捕获中存在 6 份自定义 `mdpc-2` 点云：

| 状态 | 文件 | 原始点数 |
|---|---|---:|
| Hero | `forest-1024-v3-moretrees-512_3.bin` | 262,144 |
| Agentic | `1ea414f2be20f9c91d05f0ba3cc1fa70-df9.bin` | 65,515 |
| Sidekick | `0521_Submerged_Arches_and_Verdant_Ruins-512-df9.bin` | 262,144 |
| Online | `x_mj-10-pointcloud-512_2.bin` | 262,144 |
| Retail | `retaila-512_2_d822ff50-b555-475c-a34a-52d453fa5653-df9.bin` | 262,144 |
| Marketing | `minipointcloud-256-df9.bin` | 65,536 |

这些资源尚未本地化。准备脚本从 `source-asset-inventory.json` 中读取已捕获 URL，下载到 `public/assets/three/source/` 并离线解码。页面运行时不得访问 Shopify CDN。

### 7.2 预解码格式

`mdpc-2` 的输入合同固定如下，不在浏览器主线程解码：

- `[0,4)` 为 little-endian UInt32 `headerLength`；随后是等长 UTF-8 JSON，无 NUL 和 padding。
- Header 必须包含 `format: "mdpc-2"`、正整数 `N`、整数 `qpPos`、正整数 `chromaSub`、6 个有限数构成的 `bbox`、`codec: "deflate"`，以及 `posLen`、`yLen`、`cbLen`、`crLen`。
- Header 后依次为 POS、Y、Cb、Cr 四个独立 zlib-wrapped deflate 流；四段长度之和必须严格等于文件剩余长度。
- POS inflate 后必须恰好包含 `N` 个 unsigned LEB128。Morton code 从 `0n` 开始累加无符号 delta，无 ZigZag；按每 bit 的 X、Y、Z 顺序反交错，再用 `bbox` 和 `qMax=(1<<qpPos)-1` 恢复坐标。
- Y inflate 长度必须为 `N`；Cb、Cr 必须各为 `ceil(N/chromaSub)`。点 `i` 使用 `j=floor(i/chromaSub)`、`Cb'=Cb[j]-128`、`Cr'=Cr[j]-128`，再计算 `r=(Y+1.402Cr')/255`、`g=(Y-0.344136Cb'-0.714136Cr')/255`、`b=(Y+1.772Cb')/255` 并夹紧到 0–1。
- 解码器拒绝截断、尾随数据、错误字段类型、非有限 bounds、`qpPos` 超出 1–30、未终止或过长 LEB128、Morton 溢出、inflate 长度不符和 POS 未完全消费。重复 Morton code 与 delta 0 合法。

每份源文件必须通过“Header 点数、输出点数、bounds、RGB 0–1、四段完全消费”校验；准备步骤还输出正面／侧面点云预览 PNG，人工对照章节 Cover。任何一项失败都视为解码失败，不能仅以脚本退出码 0 判定成功。

准备脚本向 `public/assets/three/processed/` 输出本地 `SPC1`：固定魔数和版本、点数、`bboxMin`、`bboxSize`、normalized `Uint16 × 3` 位置、normalized `Uint8 × 3` RGB，以及稳定点顺序。它同时生成包含输入／输出 SHA-256、文件大小、点数、bounds、颜色范围和预览图路径的 `manifest.json`。Shader 使用每个状态独立 bounds 恢复坐标。262,144 点状态约占 2.25 MiB，而不是常驻 Float32 position + color。

### 7.3 数量标准化

- 桌面主层固定为原生 `512² = 262,144` 点。
- 262,144 点资产保留原始点数和顺序。
- 65k 资产使用稳定 hash 重采样到 262,144，并加入受 bounds 约束的微小偏移，不能简单原位复制。
- 桌面增加 65,536 个程序化雾／速度粒子，合计约 327,680 点。
- 手机从同一资产按稳定 stride 取 65,536 点，不绘制额外雾层。

准备脚本分别写出 `processed/desktop/manifest.json` 和 `processed/mobile/manifest.json`，避免手机下载桌面 262,144 点文件。

“原始有效采样数”与“最终绘制点数”分别记录在 manifest 中，不能把重采样后的 262,144 宣称为原资产密度。

全部真实和程序化目标先按各自 bounds 归一化到 0–1，再计算 30-bit Morton code（每轴 10 bit）并稳定排序。Morph 使用排序后的同索引点配对；同 Morton code 以原始稳定 seed 打破平局。每段转场离线记录位移分布；长路径定义为位移超过联合 bounds 对角线的 80%（`D / 1.25`），其占比不得超过 1%，且 P95/P50 不高于 3.5。原先的 `1.25 × D` 写法因任意两点距离恒不超过联合 AABB 对角线而无法触发，现按此数学勘误执行。未通过时只能调整目标轴向、bounds 或确定性分块配对，不能在运行时随机换点。

### 7.4 程序化状态

其余 5 个章节使用固定 seed 生成确定性目标点位：

- Operations：明亮球面弧、轨道和稀疏物流尘埃。
- Shop app：高饱和紫色扭曲环形隧道。
- Payments：向远端汇聚的粉紫色射线束。
- Finance：青绿色阶梯、层叠网格和现金流曲线。
- Developer：黑白径向云团与终端网格碎片。

程序化点位只生成一次，正常动画帧不在 CPU 重算。

## 8. GPU 粒子与 Noise Shader

活动 Geometry 只持有相邻两个状态：`aPositionFrom`、`aPositionTo`、`aColorFrom`、`aColorTo`、`aSeed` 和 `aSize`。

核心 Uniform 包含 `uTime`、`uMorph`、两组 bounds、`uNoiseAmplitude`、`uNoiseFrequency`、`uScrollVelocity`、`uPointScale`、`uPixelRatio`、`uPaletteMix` 和 `uOpacity`。

Vertex Shader 按以下顺序工作：

1. 解量化 from/to 位置。
2. 使用平滑曲线完成 Morph。
3. 叠加基于稳定 seed 的低频 3D Simplex/Curl Noise。
4. 使用滚动速度产生方向性位移和屏幕空间拉伸参数。
5. 根据相机距离计算近大远小的粒径。

Fragment Shader 使用 `gl_PointCoord` 生成柔边核心与弱光晕，并根据屏幕空间速度方向生成椭圆拉伸。粒子开启深度测试；核心层写入深度，雾层不写深度。Glow 由 Shader 和第二粒子层完成，不引入 EffectComposer 或 Bloom。

每帧只更新 Uniform、相机矩阵和对象变换。只有跨越章节边界时才替换 from/to Attribute；正常 RAF 中禁止逐粒子写入 `BufferAttribute`。

## 9. 真实 3D 环形文字

现有 `National2-Regular.woff2` 在准备步骤中转换为本地 Three.js typeface JSON，运行时使用 `FontLoader` 和 `TextGeometry`。

- 文本为 4 组 “Everywhere”，共 40 个字形。
- 每个字形有真实挤出深度；桌面启用小幅 bevel，手机关闭 bevel 并减少曲线分段。
- Hero 初始 Camera 使用桌面 `42°`、手机 `48°` 的垂直 FOV，Ring 平面到 Camera 的初始轴向距离 `d=10` 世界单位。设视口为 `W × H`，则 `worldPerPx = 2d·tan(FOV/2)/H`。
- 桌面环半径为 `0.37·min(W,H)·worldPerPx`，环中心 Y 为 `(0.50-0.42)·H·worldPerPx`，目标字高为 `0.175·H·worldPerPx`。
- 手机环半径为 `0.45·min(W,H)·worldPerPx`，环中心 Y 为 `(0.50-0.43)·H·worldPerPx`，目标字高为 `0.14·H·worldPerPx`。
- 挤出深度为目标字高的 6%；桌面 bevel size 为目标字高的 0.8%，手机 bevel 为 0。
- 字形按上述世界尺寸沿 3D 圆环切线排布，resize 后用公式重算，不依赖 CSS 像素直接写入 Three.js 坐标。
- 字面与侧面使用两种材质，保留侧面厚度、法线和背面空间关系。
- 字形变换后合并为少量 Geometry，避免 40 个独立 draw call。
- 字环与粒子使用同一 Scene 和 Camera，产生真实透视、视差和遮挡。
- Hero 进入 Agentic 前字环完全退出。

旧 `HeroRing` 组件只作为 fallback；Three.js ready 时必须隐藏，不能出现双影。

## 10. 滚动时间线与镜头

Three.js 初始化等待 `markup.main` 注入，再查询 11 个 section。`ResizeObserver` 负责内容高度、字体和视口变化后的重新测量。

设 `V=max(window.innerHeight,1)`。Hero 使用原始 `160lvh` 舞台；`heroStart=hero.offsetTop`，`heroEnd=hero.offsetTop+hero.offsetHeight-V`，状态 0→1 的唯一转场区间为 `[heroStart,heroEnd]`。Hero 进度由该真实几何计算，不再维护另一条 `0.62 × viewport` 常量。

章节首屏通过“包含该章节 `h2` 的直接子节点”识别。设状态 `i+1` 首屏的绝对顶部为 `A[i+1]`，状态 `i→i+1`（`i=1..9`）的原始区间为 `[A[i+1]-0.82V, A[i+1]-0.18V]`。区间内使用 `smoothstep`；区间之间保持前一目标状态。

时间线按以下顺序解析，保证任意滚动位置只有一个结果：

1. `y<=heroStart`：保持 Hero，`from=to=0`、`mix=0`。
2. `heroStart<y<heroEnd`：Hero→Agentic，`from=0`、`to=1`。
3. `heroEnd<=y<第一章节转场起点`：保持 Agentic，`from=to=1`。
4. 落入任一章节转场区间：使用该唯一的 `i→i+1`。
5. 两个转场区间之间：保持上一转场的目标状态。
6. 最后一个区间结束后：保持 Developer，`from=to=10`、`mix=0`。

正常页面结构下区间不会重叠。重新测量若发现两个原始区间重叠，以两区间中心点的中点同时截断前一区间终点和后一区间起点；不得让两个 Morph 同时生效。区间宽度小于 `0.1V` 或 section 顺序异常时进入 `failed` 静态 fallback。

ScrollDirector 输出：

```text
fromIndex
toIndex
mix
scrollVelocity
heroProgress
isStageVisible
```

`scenePresets` 对 Camera position、Camera quaternion、look direction、粒子 Morph、palette、Noise、粒径、透明度、速度拉伸和字环变换进行插值。Camera quaternion 使用 slerp。

滚动事件只设置 dirty flag；连续计算发生在唯一 RAF。现有 IntersectionObserver 继续只负责 `SectionNavigator` 高亮，不参与镜头进度。Hero 或任一章节首屏位于 `[-V,2V]` 预热范围时 `isStageVisible=true`；否则正文黑底已完全遮挡 Canvas，绘制循环暂停但保留 Context。

快速滚动可以跨过多个章节。Director 根据绝对 DOM 几何直接选择相邻状态，不依赖播放完前一动画；反向滚动完全可逆。初始化先测量当前 `scrollY`，加载结束后再次测量，再绘制当前深链状态的首帧，绝不先显示 Hero 状态。

## 11. 场景视觉合同

10 个章节以 `outputs/shopify-editions-spring26-clone/visual-qa/clean-cover-desktop-contact-v5.jpg` 和手机对应图为构图／色彩真值：

| 状态 | 视觉合同 |
|---|---|
| Hero | 黑白粒子森林、完整白色字环、缓慢呼吸 |
| Agentic | 灰紫径向穿梭，镜头向深处推进 |
| Sidekick | 蓝紫雾状空间，运动更柔和 |
| Online | 蓝绿林地与纵深结构 |
| Retail | 桃杏色柔雾和近景颗粒 |
| Marketing | 暗紫径向爆发与更强速度感 |
| Operations | 明亮行星弧面与稀疏轨迹 |
| Shop app | 高饱和紫色孔洞／隧道 |
| Payments | 粉紫放射线和汇聚中心 |
| Finance | 青绿色阶梯和层叠结构 |
| Developer | 黑白径向云团和高反差终点 |

章节间不得出现黑帧、闪白、静态 Cover 硬切、旧章节粒子残影或镜头瞬移。

## 12. 桌面与手机质量档位

### 12.1 桌面高保真档

适用条件：视口宽度至少 940 px 且 WebGL2 可用。

- 主点云 262,144 点，雾／速度层 65,536 点。
- DPR 上限 2。
- 完整 Noise、深度核心层、方向性拉伸和高质量 3D 字环。
- 不根据短时掉帧自动降低粒子数或 DPR。
- resize 只重设分辨率和投影，不重建 WebGL Context。

### 12.2 手机降级档

适用条件：视口宽度小于 940 px。

- 主点云 65,536 点，不绘制额外雾层。
- DPR 为 1–1.25，最高 30 FPS。
- 减少 Noise octave、字形曲线分段和材质复杂度，关闭 bevel。
- 保留章节主体形态、配色和镜头方向。

跨越 940 px 断点时只重建 Particle Geometry 和 Ring Geometry，不重建 Renderer；操作在 resize 停止后防抖执行。

## 13. 生命周期、错误与降级

### 13.1 初始化顺序

1. 等待内容 HTML 注入。
2. 检测 WebGL2 和 `prefers-reduced-motion`。
3. 创建 Renderer、Scene 和 Camera。
4. 根据桌面／手机档读取对应 manifest；并发数最多 3，加载全部 6 个真实目标、生成全部 5 个程序化目标并加载字体。
5. 验证 manifest、SPC1 hash、点数和 bounds；建立 11 个可立即切换的 CPU 量化目标。GPU 仍只上传当前 from/to 两组 Attribute。
6. 重新测量当前 `scrollY`，解析深链对应状态，编译 Shader 并渲染该状态首帧。
7. 首帧成功后设置 `data-three-state="ready"`。

进入 `ready` 后不存在“目标仍在加载”状态。任一真实点云、程序化目标、字体或 Shader 初始化失败时均设置 `failed`，整页继续使用现有静态视觉；不得暂时显示上一章节粒子或错误代理。

### 13.2 运行时错误

- `webglcontextlost`：监听器调用 `preventDefault()`，暂停 RAF，清除 ready 状态并立即恢复静态 Cover。
- `webglcontextrestored`：重新创建 GPU 资源并尝试一次恢复；失败后本次会话保持 fallback。
- `visibilitychange` / `pagehide`：暂停 RAF；返回时按绝对滚动位置恢复，不补播隐藏期间动画。
- VideoModal 打开时暂停时间动画，保留当前画面。

### 13.3 清理

React StrictMode、HMR 和卸载时必须清理唯一 RAF、ResizeObserver、IntersectionObserver、`matchMedia` 与其他事件监听器、Geometry、Material、Texture、字体 Geometry、GPU Attribute、Renderer、WebGL Context 和根节点 Three.js 状态。Renderer 清理使用 `setAnimationLoop(null)`、`dispose()`，卸载时执行 `forceContextLoss()`。

任何时候页面只能存在 1 个 Three.js Canvas、1 个 Renderer 和 1 个活动 RAF。

### 13.4 减少动态效果

`prefers-reduced-motion: reduce` 不运行 Three.js，直接保留现有 Hero PNG、CSS 字环和 20 张章节 Cover；现有 smooth scroll 同时保持关闭。运行中切换该系统偏好时，立即在 Three.js 与静态 fallback 之间安全切换。

## 14. 可访问性与交互回归

- Canvas 为 `aria-hidden="true"` 且 `pointer-events: none`。
- 原始 Hero `h1[aria-label="Everywhere"]` 保留。
- Skip link、章节锚点和 “Back to navigation” 保持原行为。
- Search、Editions、手机菜单、章节浮动导航和 VideoModal 的层级与焦点管理不变。
- 深链直接进入任意章节时，以当前绝对位置初始化对应状态，不从 Hero 补播。
- 静态 fallback 下全部 219 篇内容与交互仍可用。

## 15. 验收标准

### 15.1 视觉检查

桌面基准渲染区使用 `1425 × 891`：

- Hero 0%：完整粒子森林、完整字环和底部导航。
- Hero 约 30%：字环有明显相机视差，粒子开始定向穿梭。
- Hero 约 60%：字环完全退出，Agentic 目标状态落位。
- 每个章节锚点前后各截一帧，与 clean cover 真值对照。
- 快速滚动停止后 150–250 ms 内稳定到目标形态。
- 反向滚动无状态跳跃、无错误 Attribute 配对。
- 任意章节停留 3 秒无突然重排、周期性爆闪或边界裁切。

粒子必须具备近大远小、柔边 Alpha、深度层次、局部遮挡、停滚低频呼吸和滚动方向拉伸，不能呈现为平面噪点贴图。

字环必须具备真实厚度、侧面、透视和同场景遮挡，且不存在 WebGL 字环与旧 CSS 字环双影。

### 15.2 Safari 性能底线

桌面基准机固定为当前工作机：MacBook Air `Mac17,3`、Apple M5 10-core GPU、24 GB 内存、macOS 26.5.2 `25F84`、Safari 26.5.2 `21624.2.5.11.8`。浏览器表面为 1440 × 900，页面渲染区为 1425 × 891，Renderer DPR 上限为 2。

开发环境暴露只读 `window.__EDITIONS_THREE_DEBUG__`，记录 rAF timestamp、当前状态、Renderer info 和 context 事件，并提供固定 30 秒的 Hero→Developer 线性滚动探针。每轮先预热 2 秒并丢弃预热样本；FPS 按 `1000 / frameDelta` 计算：

- 10 秒稳定场景有效样本的中位帧率至少 50 FPS。
- 30 秒固定滚动探针的 P5 至少 35 FPS。
- 优先用 `PerformanceObserver` 的 `longtask` 记录超过 50 ms 的任务；Safari 不提供该 entry type 时，以前台 rAF delta 超过 50 ms 作为代理，不多于 3 次／30 秒。
- 连续运行 60 秒无黑帧、Shader 编译错误或 Context Loss。
- 页面前后台切换正确暂停／恢复，后台样本不计入性能统计。
- 顶部与 Developer 往返 3 次后，`renderer.info.memory` 和 program 数在第 1 次完整往返后不再增长；Safari Web Content 进程在每次静置 30 秒后的 RSS，第 3 次相对第 1 次增量不得超过 64 MiB。

手机最低实机基准为 iPhone 13（A15）或同等／更高性能设备、iOS Safari 26、375 × 812 CSS viewport、Renderer DPR 1.25。使用同一采样法，10 秒稳定场景中位至少 28 FPS、P5 至少 20 FPS，30 秒滚动无 context loss。仅桌面响应式模拟不能声明手机性能验收通过。

### 15.3 工程验证

- `npm run build` 成功。
- 控制台无 React、Three.js、Shader、资源 404 或 WebGL 错误。
- 开发模式 StrictMode 重挂载后仍只有一个 Canvas 和一个 RAF。
- 运行时不请求 Shopify CDN 或其他未本地化 WebGL 资源。
- WebGL 初始化失败、`prefers-reduced-motion` 和 `webglcontextlost` 均显示完整静态 fallback。
- Search、Editions、手机菜单、全部锚点和 VideoModal 回归通过。

## 16. 实施顺序约束

实施计划必须按照以下依赖顺序展开：

1. 本地化并预解码 6 份点云，产出可验证的 `SPC1` 文件。
2. 建立 Three.js 生命周期外壳、fallback 和单 Canvas 合同。
3. 实现桌面／手机 ParticleField 与 Shader。
4. 实现真实 3D RingText。
5. 建立 11 状态 preset 与 ScrollDirector。
6. 连接页面透明舞台和暂停／恢复逻辑。
7. 完成错误恢复、StrictMode 清理和交互回归。
8. 使用桌面／手机连续截图进行视觉校准和 Safari 性能验证。

在 6 份真实点云预解码验证通过前，不开始用程序化形态掩盖资产解析问题。
