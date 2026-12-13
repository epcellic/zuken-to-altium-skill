Procedure Log(S : String);
Var F : TextFile;
Begin
    AssignFile(F, '@WORK@\log.txt');
    If FileExists('@WORK@\log.txt') Then Append(F) Else Rewrite(F);
    WriteLn(F, S);
    CloseFile(F);
End;

Function CountObj(B : IPCB_Board; K : Integer) : String;
Var It : IPCB_BoardIterator; O : IPCB_Object; N : Integer;
Begin
    N := 0;
    It := B.BoardIterator_Create;
    It.AddFilter_ObjectSet(MkSet(K));
    It.AddFilter_LayerSet(AllLayers);
    It.AddFilter_Method(eProcessAll);
    O := It.FirstPCBObject;
    While O <> Nil Do Begin N := N + 1; O := It.NextPCBObject; End;
    B.BoardIterator_Destroy(It);
    Result := IntToStr(N);
End;

Procedure Conns(B : IPCB_Board);
Var It : IPCB_BoardIterator; C : IPCB_Connection; N : Integer;
Begin
    B.ConnectivelyValidateNets;
    It := B.BoardIterator_Create;
    It.AddFilter_ObjectSet(MkSet(eConnectionObject));
    It.AddFilter_LayerSet(AllLayers);
    It.AddFilter_Method(eProcessAll);
    C := It.FirstPCBObject; N := 0;
    While C <> Nil Do Begin
        N := N + 1;
        If N < 60 Then Log('unrouted ' + C.Net.Name);
        C := It.NextPCBObject;
    End;
    B.BoardIterator_Destroy(It);
    Log('unrouted total ' + IntToStr(N));
End;

Procedure Main;
Var Doc : IServerDocument; B : IPCB_Board;
Begin
    Log('start');
    Doc := Client.OpenDocument('PCB', '@WORK@\in.PcbDoc');
    Client.ShowDocument(Doc);
    Doc.SetFileName('@WORK@\out.PcbDoc');
    Doc.DoFileSave('PCB Binary Files (*.PcbDoc)');
    Log('saved');
    Client.CloseDocument(Doc);
    Doc := Client.OpenDocument('PCB', '@WORK@\out.PcbDoc');
    Client.ShowDocument(Doc);
    B := PCBServer.GetCurrentPCBBoard;
    Log('reopened vias ' + CountObj(B, eViaObject) + ' pads ' + CountObj(B, ePadObject) + ' comps ' + CountObj(B, eComponentObject) + ' nets ' + CountObj(B, eNetObject));
    Conns(B);
    Log('done');
End;
