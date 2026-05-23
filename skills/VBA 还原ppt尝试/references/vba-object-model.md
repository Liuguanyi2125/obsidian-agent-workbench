# VBA Object Model Notes

本 skill 输出的是 PowerPoint VBA。

## 核心对象

- `Application`：PowerPoint 应用实例。
- `Presentation`：目标演示文稿，通常使用 `ActivePresentation`。
- `Slide`：重建画布。
- `Shape`：所有文本、矩形、线条、图片的统一容器。
- `TextFrame.TextRange`：可编辑文字。
- `FillFormat`：形状填充。
- `LineFormat`：边框和线条。
- `ShapeRange.Group`：把同一图表或模块的对象组合。

## 常用 API

```vba
Set sld = ActivePresentation.Slides.Add(1, ppLayoutBlank)
Set shp = sld.Shapes.AddTextbox(msoTextOrientationHorizontal, left, top, width, height)
Set shp = sld.Shapes.AddShape(msoShapeRectangle, left, top, width, height)
Set shp = sld.Shapes.AddLine(x1, y1, x2, y2)
Set shp = sld.Shapes.AddPicture(filePath, msoFalse, msoTrue, left, top, width, height)
```

## 坐标换算

源图像是像素坐标，PowerPoint 是点位坐标。脚本生成的 `.bas` 会写入：

```vba
Private Const SRC_W As Double = 1920
Private Const SRC_H As Double = 1080
Private Const SLIDE_W As Double = 960
Private Const SLIDE_H As Double = 540
```

并用：

```vba
XPt = x * SLIDE_W / SRC_W
YPt = y * SLIDE_H / SRC_H
```

## Mac / Windows 路径

PowerPoint Mac 使用 `/`，Windows 使用 `\`。生成的 VBA 必须包含：

```vba
#If Mac Then
    PathSeparator = "/"
#Else
    PathSeparator = "\"
#End If
```

## 安全边界

- 不生成访问网络、执行 shell、读写任意系统目录的 VBA。
- 图片路径只引用当前 PPT 所在目录下的 `crops/`。
- 不写 `Auto_Open`、`Workbook_Open`、`Document_Open` 这类自动执行宏。
