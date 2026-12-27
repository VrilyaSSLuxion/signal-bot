//+------------------------------------------------------------------+
//| SignalBot_Anzeige: zeichnet die Signale des Python-Bots.         |
//| Handelt nicht. Liest Common\Files\signalbot\<Symbol>.csv         |
//+------------------------------------------------------------------+
#property copyright "Signal-Bot"
#property version   "1.00"
#property indicator_chart_window
#property indicator_plots 0

input bool InpEinzelsignale = true;  // Signale einzelner Streams zeigen
input int  InpTage          = 7;     // So viele Tage zurück zeigen
input int  InpLinienStunden = 4;     // Länge der Linien für Einstieg, SL, TP

#define PRE "SBA_"
string g_file;
ulong  g_size = 0;

int OnInit()
  {
   g_file = "signalbot\\" + _Symbol + ".csv";
   EventSetTimer(2);
   Update();
   return(INIT_SUCCEEDED);
  }

void OnDeinit(const int reason)
  {
   EventKillTimer();
   ObjectsDeleteAll(0, PRE);
  }

int OnCalculate(const int rates_total, const int prev_calculated, const int begin, const double &price[])
  {
   return(rates_total);
  }

void OnTimer() { Update(); }

int OpenFile(const string name)
  {
   return(FileOpen(name, FILE_READ | FILE_TXT | FILE_ANSI | FILE_COMMON | FILE_SHARE_READ | FILE_SHARE_WRITE, 0, CP_UTF8));
  }

void Update()
  {
   ShowStatus();
   int h = OpenFile(g_file);
   if(h == INVALID_HANDLE)
      return;
   ulong size = FileSize(h);
   if(size != g_size)   // nur bei neuen Signalen neu zeichnen
     {
      ObjectsDeleteAll(0, PRE + "S");
      int n = 0;
      while(!FileIsEnding(h))
        {
         string p[];
         if(StringSplit(FileReadString(h), ';', p) >= 7)
            DrawSignal(n++, p);
        }
      g_size = size;
     }
   FileClose(h);
   ChartRedraw();
  }

void DrawSignal(const int n, const string &p[])
  {
   datetime t = (datetime)StringToInteger(p[1]);
   if(t < TimeCurrent() - InpTage * 86400)
      return;
   bool   agreed = (p[0] == "SIGNAL"), buy = (p[2] == "long");
   double price = StringToDouble(p[3]), sl = StringToDouble(p[4]), tp = StringToDouble(p[5]);
   if(price <= 0 || (!agreed && !InpEinzelsignale))
      return;
   color  c = buy ? clrLimeGreen : clrTomato;
   string id = PRE + "S" + IntegerToString(n) + "_";
   string tip = (agreed ? "ABSTIMMUNG " : "Einzelsignal ") + (buy ? "KAUF" : "VERKAUF") + "\n" + p[6];
   ObjectCreate(0, id + "A", OBJ_ARROW, 0, t, price);
   ObjectSetInteger(0, id + "A", OBJPROP_ARROWCODE, buy ? 233 : 234);
   ObjectSetInteger(0, id + "A", OBJPROP_ANCHOR, buy ? ANCHOR_TOP : ANCHOR_BOTTOM);
   ObjectSetInteger(0, id + "A", OBJPROP_COLOR, c);
   ObjectSetInteger(0, id + "A", OBJPROP_WIDTH, agreed ? 5 : 1);
   ObjectSetString(0, id + "A", OBJPROP_TOOLTIP, tip);
   if(!agreed)
      return;
   Level(id + "E", t, price, clrOrange, "Einstieg");
   Level(id + "L", t, sl, clrTomato, "SL");
   Level(id + "T", t, tp, clrLimeGreen, "TP");
  }

void Level(const string id, const datetime t, const double price, const color c, const string text)
  {
   if(price <= 0)
      return;
   datetime t2 = t + InpLinienStunden * 3600;
   ObjectCreate(0, id, OBJ_TREND, 0, t, price, t2, price);
   ObjectSetInteger(0, id, OBJPROP_COLOR, c);
   ObjectSetInteger(0, id, OBJPROP_WIDTH, 2);
   ObjectSetInteger(0, id, OBJPROP_RAY_RIGHT, false);
   ObjectSetInteger(0, id, OBJPROP_SELECTABLE, false);
   ObjectCreate(0, id + "x", OBJ_TEXT, 0, t, price);
   ObjectSetString(0, id + "x", OBJPROP_TEXT, text + " " + DoubleToString(price, _Digits));
   ObjectSetInteger(0, id + "x", OBJPROP_COLOR, c);
   ObjectSetInteger(0, id + "x", OBJPROP_ANCHOR, ANCHOR_RIGHT);
   ObjectSetInteger(0, id + "x", OBJPROP_FONTSIZE, 9);
  }

void ShowStatus()
  {
   string text = "Signal-Bot: aus";
   color  c = clrGray;
   int h = OpenFile("signalbot\\status.csv");
   if(h != INVALID_HANDLE)
     {
      string p[];
      if(StringSplit(FileReadString(h), ';', p) >= 4)
         if(TimeGMT() - (datetime)StringToInteger(p[0]) < 120)
           {
            text = "Signal-Bot: " + p[1] + ", " + p[2] + " von " + p[3] + " Streams lesbar";
            c = (StringToInteger(p[2]) >= 2) ? clrLimeGreen : clrOrange;
           }
      FileClose(h);
     }
   string id = PRE + "Status";
   if(ObjectFind(0, id) < 0)
     {
      ObjectCreate(0, id, OBJ_LABEL, 0, 0, 0);
      ObjectSetInteger(0, id, OBJPROP_CORNER, CORNER_LEFT_LOWER);
      ObjectSetInteger(0, id, OBJPROP_ANCHOR, ANCHOR_LEFT_LOWER);
      ObjectSetInteger(0, id, OBJPROP_XDISTANCE, 10);
      ObjectSetInteger(0, id, OBJPROP_YDISTANCE, 20);
      ObjectSetInteger(0, id, OBJPROP_FONTSIZE, 11);
     }
   ObjectSetString(0, id, OBJPROP_TEXT, text);
   ObjectSetInteger(0, id, OBJPROP_COLOR, c);
  }
//+------------------------------------------------------------------+
