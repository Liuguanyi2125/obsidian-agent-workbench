Attribute VB_Name = "GordenIncrementalSafeAdapter"
Option Explicit

' Auditable source only. This repository does NOT ship or claim an installed PPAM.
' The controller may call these fixed entry points only after separately compiling,
' signing, hashing and approving a PPAM. There are deliberately no Auto_Open/
' Auto_Close handlers, shell calls, network calls, or presentation open/save/quit
' operations in this module.

Public Const GORDEN_ADAPTER_API_VERSION As String = "gorden-powerpoint-vba.v1"
Private Const SESSION_MARKER As String = "/Library/Containers/com.microsoft.Powerpoint/Data/Documents/GordenPPTIncremental/session-"
Private Const ERR_BASE As Long = vbObjectError + 27100

Private Function IsLowerHex32(ByVal value As String) As Boolean
    Dim i As Long
    Dim ch As String

    If Len(value) <> 32 Then Exit Function
    For i = 1 To Len(value)
        ch = Mid$(value, i, 1)
        If InStr(1, "0123456789abcdef", ch, vbBinaryCompare) = 0 Then Exit Function
    Next i
    IsLowerHex32 = True
End Function

Private Sub GuardPrivateSessionPresentationPath(ByVal expectedFullName As String)
    Dim markerPosition As Long
    Dim userNameValue As String
    Dim sessionTail As String
    Dim slashPosition As Long
    Dim sessionIdentifier As String
    Dim fileNameValue As String
    Dim i As Long
    Dim ch As String

    If Len(expectedFullName) = 0 Then Err.Raise ERR_BASE + 1, , "expected_full_name_required"
    If StrComp(Left$(expectedFullName, 7), "/Users/", vbBinaryCompare) <> 0 Then _
        Err.Raise ERR_BASE + 2, , "presentation_outside_private_session"
    If InStr(1, expectedFullName, "..", vbBinaryCompare) <> 0 Or _
       InStr(1, expectedFullName, "\", vbBinaryCompare) <> 0 Or _
       InStr(1, expectedFullName, ":", vbBinaryCompare) <> 0 Then _
        Err.Raise ERR_BASE + 2, , "unsafe_private_session_path"

    markerPosition = InStr(8, expectedFullName, SESSION_MARKER, vbBinaryCompare)
    If markerPosition = 0 Or _
       InStr(markerPosition + 1, expectedFullName, SESSION_MARKER, vbBinaryCompare) <> 0 Then _
        Err.Raise ERR_BASE + 2, , "presentation_outside_private_session"
    userNameValue = Mid$(expectedFullName, 8, markerPosition - 8)
    If Len(userNameValue) < 1 Or Len(userNameValue) > 255 Or _
       InStr(1, userNameValue, "/", vbBinaryCompare) <> 0 Then _
        Err.Raise ERR_BASE + 2, , "invalid_private_session_user"
    For i = 1 To Len(userNameValue)
        ch = Mid$(userNameValue, i, 1)
        If InStr(1, "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_-", ch, vbBinaryCompare) = 0 Then _
            Err.Raise ERR_BASE + 2, , "invalid_private_session_user"
    Next i

    sessionTail = Mid$(expectedFullName, markerPosition + Len(SESSION_MARKER))
    slashPosition = InStr(1, sessionTail, "/", vbBinaryCompare)
    If slashPosition <> 33 Then Err.Raise ERR_BASE + 2, , "invalid_private_session_identifier"
    sessionIdentifier = Left$(sessionTail, 32)
    If Not IsLowerHex32(sessionIdentifier) Then _
        Err.Raise ERR_BASE + 2, , "invalid_private_session_identifier"
    fileNameValue = Mid$(sessionTail, 34)
    If Len(fileNameValue) < 6 Or Len(fileNameValue) > 255 Or _
       InStr(1, fileNameValue, "/", vbBinaryCompare) <> 0 Or _
       StrComp(Right$(fileNameValue, 5), ".pptx", vbBinaryCompare) <> 0 Then _
        Err.Raise ERR_BASE + 2, , "invalid_private_presentation_name"
End Sub

Private Function ExactOpenPresentation(ByVal expectedFullName As String) As Presentation
    Dim candidate As Presentation
    Dim hit As Presentation
    Dim hitCount As Long

    GuardPrivateSessionPresentationPath expectedFullName

    For Each candidate In Application.Presentations
        If StrComp(candidate.FullName, expectedFullName, vbBinaryCompare) = 0 Then
            hitCount = hitCount + 1
            Set hit = candidate
        End If
    Next candidate
    If hitCount <> 1 Then Err.Raise ERR_BASE + 3, , "exact_path_resolution_failed"
    Set ExactOpenPresentation = hit
End Function

Private Function ExactSlide(ByVal pres As Presentation, ByVal slideIndex As Long) As Slide
    If slideIndex < 1 Or slideIndex > pres.Slides.Count Then _
        Err.Raise ERR_BASE + 4, , "slide_out_of_range"
    Set ExactSlide = pres.Slides(slideIndex)
End Function

Private Sub GuardStableName(ByVal stableName As String)
    Dim i As Long
    Dim ch As String

    If Len(stableName) < 8 Or Len(stableName) > 128 Then _
        Err.Raise ERR_BASE + 5, , "invalid_stable_name"
    If Left$(stableName, 7) <> "Gorden_" Then _
        Err.Raise ERR_BASE + 5, , "invalid_stable_name"
    For i = 1 To Len(stableName)
        ch = Mid$(stableName, i, 1)
        If InStr(1, "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_-", ch, vbBinaryCompare) = 0 Then _
            Err.Raise ERR_BASE + 5, , "invalid_stable_name"
    Next i
End Sub

Private Sub GuardUniqueName(ByVal targetSlide As Slide, ByVal stableName As String)
    Dim shp As Shape
    For Each shp In targetSlide.Shapes
        If StrComp(shp.Name, stableName, vbBinaryCompare) = 0 Then _
            Err.Raise ERR_BASE + 6, , "stable_name_already_exists"
    Next shp
End Sub

Private Function ExactNamedShape(ByVal targetSlide As Slide, ByVal stableName As String) As Shape
    Dim shp As Shape
    Dim hit As Shape
    Dim hitCount As Long

    GuardStableName stableName
    For Each shp In targetSlide.Shapes
        If StrComp(shp.Name, stableName, vbBinaryCompare) = 0 Then
            hitCount = hitCount + 1
            Set hit = shp
        End If
    Next shp
    If hitCount <> 1 Then Err.Raise ERR_BASE + 16, , "named_shape_not_unique"
    Set ExactNamedShape = hit
End Function

Private Function SessionDirectory(ByVal presentationFullName As String) As String
    Dim slashPosition As Long
    GuardPrivateSessionPresentationPath presentationFullName
    slashPosition = InStrRev(presentationFullName, "/")
    If slashPosition < 1 Then Err.Raise ERR_BASE + 7, , "invalid_session_path"
    SessionDirectory = Left$(presentationFullName, slashPosition)
End Function

Private Sub GuardGeometry(ByVal leftValue As Single, ByVal topValue As Single, _
                          ByVal widthValue As Single, ByVal heightValue As Single)
    If leftValue < -100000! Or leftValue > 100000! Then Err.Raise ERR_BASE + 8, , "left_out_of_range"
    If topValue < -100000! Or topValue > 100000! Then Err.Raise ERR_BASE + 9, , "top_out_of_range"
    If widthValue <= 0! Or widthValue > 100000! Then Err.Raise ERR_BASE + 10, , "width_out_of_range"
    If heightValue <= 0! Or heightValue > 100000! Then Err.Raise ERR_BASE + 11, , "height_out_of_range"
End Sub

Public Function GordenAddTextBox(ByVal expectedFullName As String, _
                                 ByVal slideIndex As Long, _
                                 ByVal stableName As String, _
                                 ByVal textValue As String, _
                                 ByVal leftValue As Single, _
                                 ByVal topValue As Single, _
                                 ByVal widthValue As Single, _
                                 ByVal heightValue As Single) As String
    Dim pres As Presentation
    Dim targetSlide As Slide
    Dim created As Shape

    GuardStableName stableName
    GuardGeometry leftValue, topValue, widthValue, heightValue
    Set pres = ExactOpenPresentation(expectedFullName)
    Set targetSlide = ExactSlide(pres, slideIndex)
    GuardUniqueName targetSlide, stableName
    Set created = targetSlide.Shapes.AddTextbox(msoTextOrientationHorizontal, leftValue, topValue, widthValue, heightValue)
    created.Name = stableName
    created.TextFrame.TextRange.Text = textValue
    GordenAddTextBox = "OK"
End Function

Public Function GordenAddShape(ByVal expectedFullName As String, _
                               ByVal slideIndex As Long, _
                               ByVal stableName As String, _
                               ByVal shapeKind As String, _
                               ByVal leftValue As Single, _
                               ByVal topValue As Single, _
                               ByVal widthValue As Single, _
                               ByVal heightValue As Single) As String
    Dim pres As Presentation
    Dim targetSlide As Slide
    Dim created As Shape
    Dim shapeType As MsoAutoShapeType

    GuardStableName stableName
    GuardGeometry leftValue, topValue, widthValue, heightValue
    Select Case shapeKind
        Case "rectangle": shapeType = msoShapeRectangle
        Case "rounded_rectangle": shapeType = msoShapeRoundedRectangle
        Case "ellipse": shapeType = msoShapeOval
        Case Else: Err.Raise ERR_BASE + 12, , "shape_kind_not_allowlisted"
    End Select
    Set pres = ExactOpenPresentation(expectedFullName)
    Set targetSlide = ExactSlide(pres, slideIndex)
    GuardUniqueName targetSlide, stableName
    Set created = targetSlide.Shapes.AddShape(shapeType, leftValue, topValue, widthValue, heightValue)
    created.Name = stableName
    GordenAddShape = "OK"
End Function

Public Function GordenAddPicture(ByVal expectedFullName As String, _
                                 ByVal slideIndex As Long, _
                                 ByVal stableName As String, _
                                 ByVal approvedAssetFullName As String, _
                                 ByVal leftValue As Single, _
                                 ByVal topValue As Single, _
                                 ByVal widthValue As Single, _
                                 ByVal heightValue As Single) As String
    Dim pres As Presentation
    Dim targetSlide As Slide
    Dim created As Shape
    Dim allowedPrefix As String

    GuardStableName stableName
    GuardGeometry leftValue, topValue, widthValue, heightValue
    Set pres = ExactOpenPresentation(expectedFullName)
    allowedPrefix = SessionDirectory(pres.FullName)
    If StrComp(Left$(approvedAssetFullName, Len(allowedPrefix)), allowedPrefix, vbBinaryCompare) <> 0 Then _
        Err.Raise ERR_BASE + 13, , "asset_outside_private_session"
    If Len(approvedAssetFullName) <= Len(allowedPrefix) Or _
       InStr(Len(allowedPrefix) + 1, approvedAssetFullName, "/", vbBinaryCompare) <> 0 Or _
       InStr(1, approvedAssetFullName, "..", vbBinaryCompare) <> 0 Or _
       InStr(1, approvedAssetFullName, "\", vbBinaryCompare) <> 0 Or _
       InStr(1, approvedAssetFullName, ":", vbBinaryCompare) <> 0 Then _
        Err.Raise ERR_BASE + 13, , "unsafe_private_asset_path"
    Select Case LCase$(Mid$(approvedAssetFullName, InStrRev(approvedAssetFullName, ".")))
        Case ".png", ".jpg", ".jpeg"
        Case Else: Err.Raise ERR_BASE + 13, , "asset_type_not_allowlisted"
    End Select
    If Dir$(approvedAssetFullName, vbNormal) = vbNullString Then _
        Err.Raise ERR_BASE + 14, , "approved_asset_missing"
    Set targetSlide = ExactSlide(pres, slideIndex)
    GuardUniqueName targetSlide, stableName
    Set created = targetSlide.Shapes.AddPicture(approvedAssetFullName, msoFalse, msoTrue, leftValue, topValue, widthValue, heightValue)
    created.Name = stableName
    GordenAddPicture = "OK"
End Function

Public Function GordenGroupShapes(ByVal expectedFullName As String, _
                                  ByVal slideIndex As Long, _
                                  ByVal stableGroupName As String, _
                                  ByVal pipeSeparatedMemberNames As String) As String
    Dim pres As Presentation
    Dim targetSlide As Slide
    Dim memberNames As Variant
    Dim nameValue As Variant
    Dim firstIndex As Long
    Dim secondIndex As Long
    Dim shp As Shape
    Dim hitCount As Long
    Dim grouped As Shape

    GuardStableName stableGroupName
    Set pres = ExactOpenPresentation(expectedFullName)
    Set targetSlide = ExactSlide(pres, slideIndex)
    GuardUniqueName targetSlide, stableGroupName
    memberNames = Split(pipeSeparatedMemberNames, "|")
    If UBound(memberNames) - LBound(memberNames) + 1 < 2 Then _
        Err.Raise ERR_BASE + 15, , "group_requires_two_members"
    For firstIndex = LBound(memberNames) To UBound(memberNames)
        For secondIndex = firstIndex + 1 To UBound(memberNames)
            If StrComp(CStr(memberNames(firstIndex)), CStr(memberNames(secondIndex)), vbBinaryCompare) = 0 Then _
                Err.Raise ERR_BASE + 17, , "duplicate_group_member_name"
        Next secondIndex
    Next firstIndex
    For Each nameValue In memberNames
        GuardStableName CStr(nameValue)
        hitCount = 0
        For Each shp In targetSlide.Shapes
            If StrComp(shp.Name, CStr(nameValue), vbBinaryCompare) = 0 Then hitCount = hitCount + 1
        Next shp
        If hitCount <> 1 Then Err.Raise ERR_BASE + 16, , "group_member_not_unique"
    Next nameValue
    Set grouped = targetSlide.Shapes.Range(memberNames).Group
    grouped.Name = stableGroupName
    GordenGroupShapes = "OK"
End Function

Public Function GordenUngroup(ByVal expectedFullName As String, _
                              ByVal slideIndex As Long, _
                              ByVal stableGroupName As String) As String
    Dim pres As Presentation
    Dim targetSlide As Slide
    Dim grouped As Shape
    Dim childIndex As Long
    Dim memberName As String
    Dim ungrouped As ShapeRange

    Set pres = ExactOpenPresentation(expectedFullName)
    Set targetSlide = ExactSlide(pres, slideIndex)
    Set grouped = ExactNamedShape(targetSlide, stableGroupName)
    If grouped.Type <> msoGroup Then Err.Raise ERR_BASE + 18, , "ungroup_target_not_group"
    If grouped.GroupItems.Count < 1 Then Err.Raise ERR_BASE + 19, , "ungroup_target_empty"
    For childIndex = 1 To grouped.GroupItems.Count
        memberName = grouped.GroupItems(childIndex).Name
        GuardStableName memberName
    Next childIndex
    Set ungrouped = grouped.Ungroup
    For childIndex = 1 To ungrouped.Count
        memberName = ungrouped(childIndex).Name
        GuardStableName memberName
        Set grouped = ExactNamedShape(targetSlide, memberName)
    Next childIndex
    GordenUngroup = "OK"
End Function
