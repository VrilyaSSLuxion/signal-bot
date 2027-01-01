//+------------------------------------------------------------------+
//| SignalBot_Dashboard: zeigt die Signale des Python-Bots im Chart. |
//| Die Knöpfe „Markt“, „Limit“, „Stop“ handeln nicht selbst: Sie geben   |
//| den Auftrag an den Bot weiter, und der setzt ihn nur auf einem   |
//| Demo-Konto um. Dateien liegen in Common\Files\signalbot\         |
//+------------------------------------------------------------------+
#property copyright "Signal-Bot"
#property version   "1.10"
#property indicator_chart_window
#property indicator_plots 0

input int  InpZeilen     = 10;     // So viele Signale zeigen (1 bis 30)
input bool InpNurSymbol  = false;  // Nur Signale von diesem Chart
input int  InpX          = 10;     // Abstand von links
input int  InpY          = 30;     // Abstand von oben
input int  InpSchrift    = 9;      // Schriftgröße
input bool InpAlarm      = false;  // Ton bei neuem Signal

#define PRE  "SBD_"
#define DIR  "signalbot\\"
#define COLS 11

string g_head[COLS] = {"Nr.", "Zeit", "Stream", "Markt", "Signal", "Einstieg", "SL", "TP1", "TP2", "TP3", "Stand"};
int    g_width[COLS] = {38, 78, 190, 62, 58, 78, 78, 78, 78, 78, 78};
string g_last = "", g_note = "", g_busy = "";
bool   g_small = false;
double g_scale = 1.0;
long   g_newest = 0;
ulong  g_busy_until = 0;

int OnInit()
  {
   g_scale = MathMax(1.0, TerminalInfoInteger(TERMINAL_SCREEN_DPI) / 96.0) * InpSchrift / 9.0;
   EventSetTimer(1);
   Update();
   return(INIT_SUCCEEDED);
  }

void OnDeinit(const int reason)
  {
   EventKillTimer();
   ObjectsDeleteAll(0, PRE);
   ChartRedraw();
  }

int OnCalculate(const int rates_total, const int prev_calculated, const int begin, const double &price[])
  {
   return(rates_total);
  }

void OnTimer() { Update(); }

int Px(const double v) { return((int)MathRound(v * g_scale)); }

string ReadAll(const string name)
  {
   int h = FileOpen(DIR + name, FILE_READ | FILE_BIN | FILE_COMMON | FILE_SHARE_READ | FILE_SHARE_WRITE);
   if(h == INVALID_HANDLE)
      return("");
   uchar data[];
   uint n = FileReadArray(h, data);
   FileClose(h);
   return(n > 0 ? CharArrayToString(data, 0, (int)n, CP_UTF8) : "");
  }

bool BotRuns()
  {
   string p[];
   return(StringSplit(ReadAll("status.csv"), ';', p) >= 4 && TimeGMT() - (datetime)StringToInteger(p[0]) < 120);
  }

void Update()
  {
   string text = ReadAll("dashboard.csv");
   bool   runs = BotRuns();
   if(g_busy != "" && GetTickCount64() > g_busy_until)
      g_busy = "";
   string state = text + (runs ? "1" : "0") + (g_small ? "s" : "g") + g_busy;
   if(state == g_last)   // nur neu zeichnen, wenn sich etwas geändert hat
      return;
   g_last = state;
   Draw(text, runs);
  }

void Draw(const string text, const bool runs)
  {
   ObjectsDeleteAll(0, PRE);
   string lines[], note = "";
   int count = StringSplit(text, '\n', lines), shown = 0, row = Px(22);
   int total = Px(12) + Px(148) + Px(8);
   for(int c = 0; c < COLS; c++)
      total += Px(g_width[c]);
   int y = InpY;
   Box("kopf", InpX, y, total, Px(28), C'33,21,48', C'132,50,155');
   Text("titel", InpX + Px(10), y + Px(6), "SIGNAL-BOT", C'246,196,83', InpSchrift + 2, true);
   Text("lauf", InpX + Px(130), y + Px(7), runs ? "Bot läuft" : "Bot ist aus, Knöpfe gehen nicht", runs ? C'34,181,115' : C'229,72,77', InpSchrift, true);
   Button("klein", InpX + total - Px(30), y + Px(4), Px(24), Px(20), g_small ? "+" : "-", C'29,21,38', C'246,196,83', "Auf- und zuklappen");
   y += Px(28);
   if(!g_small)
     {
      int back = y;
      Box("flaeche", InpX, y, total, row, C'21,18,27', C'132,50,155');
      int x = InpX + Px(10);
      for(int c = 0; c < COLS; c++)
        {
         Text("h" + IntegerToString(c), x, y + Px(4), g_head[c], C'169,155,181', InpSchrift, true);
         x += Px(g_width[c]);
        }
      y += row;
      for(int i = 0; i < count && shown < MathMin(30, MathMax(1, InpZeilen)); i++)
        {
         string p[];
         int n = StringSplit(lines[i], ';', p);
         if(n >= 2 && p[0] == "M")
            note = p[1];
         if(n < 14 || p[0] != "S" || (InpNurSymbol && p[5] != _Symbol))
            continue;
         Row(shown++, y, p, runs);
         y += row;
        }
      if(shown == 0)
        {
         Text("leer", InpX + Px(10), y + Px(4), "Noch kein Signal", C'169,155,181', InpSchrift, false);
         y += row;
        }
      Text("meldung", InpX + Px(10), y + Px(4), StringSubstr(g_busy != "" ? g_busy : note, 0, 150), g_busy != "" ? C'240,160,32' : C'169,155,181', InpSchrift, false);
      y += row;
      ObjectSetInteger(0, PRE + "flaeche", OBJPROP_YSIZE, y - back);
     }
   Newest(lines, count);
   ChartRedraw();
  }

void Row(const int k, const int y, const string &p[], const bool runs)
  {
   string id = "z" + IntegerToString(k) + "_";
   bool   buy = (p[6] == "long"), done = (p[13] == "1");
   int    digits = (int)SymbolInfoInteger(p[5], SYMBOL_DIGITS);
   string market = p[5];
   StringReplace(market, "USD", "");
   string v[COLS];
   v[0] = p[1];
   v[1] = Clock(p[2]);
   v[2] = StringSubstr("S" + p[3] + " " + p[4], 0, 27);
   v[3] = market;
   v[4] = buy ? "LONG" : "SHORT";
   for(int c = 0; c < 5; c++)
      v[5 + c] = (p[7 + c] == "") ? "-" : DoubleToString(StringToDouble(p[7 + c]), digits);
   v[10] = p[12];
   int x = InpX + Px(10);
   for(int c = 0; c < COLS; c++)
     {
      color col = C'242,242,242';
      if(c == 4)
         col = buy ? C'34,181,115' : C'229,72,77';
      else if(c == 6)
         col = C'229,72,77';
      else if(c >= 7 && c <= 9)
         col = C'34,181,115';
      else if(c < 2)
         col = C'169,155,181';
      Text(id + IntegerToString(c), x, y + Px(4), v[c], col, InpSchrift, c == 2 || c == 4);
      x += Px(g_width[c]);
     }
   if(done)
     {
      Text(id + "ok", x + Px(4), y + Px(4), "schon in MT5", C'34,181,115', InpSchrift, true);
      return;
     }
   string tip = "Nr. " + p[1] + " " + v[3] + " " + v[4] + "\nSetzt der Bot auf dem Demo-Konto um";
   color  front = runs ? clrWhite : C'109,96,120';
   // Ist der Kurs schon über den Einstieg hinaus, passt nur ein Limit, ist er noch davor, nur ein Stop
   double bid = SymbolInfoDouble(p[5], SYMBOL_BID), entry = StringToDouble(p[7]);
   bool   before = buy ? bid < entry : bid > entry;
   bool   limit = runs && (bid <= 0 || !before), stop = runs && (bid <= 0 || before);
   Button("markt_" + p[1], x, y + Px(1), Px(50), Px(19), "Markt", runs ? C'23,128,79' : C'29,21,38', front, "Zum Marktpreis. " + tip);
   Button("limit_" + p[1], x + Px(53), y + Px(1), Px(46), Px(19), "Limit", limit ? C'132,50,155' : C'29,21,38', limit ? clrWhite : C'109,96,120', "Limit-Order am Einstieg, wenn der Kurs schon weiter ist. " + tip);
   Button("stop_" + p[1], x + Px(102), y + Px(1), Px(46), Px(19), "Stop", stop ? C'154,91,18' : C'29,21,38', stop ? clrWhite : C'109,96,120', "Stop-Order am Einstieg, wenn der Kurs noch nicht dort war. " + tip);
  }

string Clock(const string unix)
  {
   datetime t = (datetime)(StringToInteger(unix) + (TimeLocal() - TimeGMT()));
   MqlDateTime d;
   TimeToStruct(t, d);
   return(StringFormat("%02d.%02d. %02d:%02d", d.day, d.mon, d.hour, d.min));
  }

void Newest(const string &lines[], const int count)
  {
   for(int i = 0; i < count; i++)
     {
      string p[];
      if(StringSplit(lines[i], ';', p) < 14 || p[0] != "S")
         continue;
      long id = StringToInteger(p[1]);
      if(InpAlarm && g_newest > 0 && id > g_newest)
         PlaySound("alert.wav");
      g_newest = MathMax(g_newest, id);
      return;
     }
  }

void OnChartEvent(const int id, const long &lparam, const double &dparam, const string &sparam)
  {
   if(id != CHARTEVENT_OBJECT_CLICK || StringFind(sparam, PRE) != 0)
      return;
   string name = StringSubstr(sparam, StringLen(PRE)), p[];
   if(name == "klein")
      g_small = !g_small;
   else if(StringSplit(name, '_', p) == 2 && (p[0] == "markt" || p[0] == "limit" || p[0] == "stop") && StringToInteger(p[1]) > 0)
     {
      if(!BotRuns())
         Busy("Der Bot läuft nicht. Bitte zuerst im Bedienfenster starten.");
      else if(g_busy != "")
         return;            // der letzte Klick wird noch bearbeitet, Doppelklick zählt nur einmal
      else if(Send(p[1], p[0]))
         Busy("Signal Nr. " + p[1] + " wird übertragen (" + (p[0] == "markt" ? "Marktpreis" : p[0] == "stop" ? "Stop-Order" : "Limit-Order") + ") ...");
      else
         Busy("Auftrag konnte nicht gespeichert werden, Fehler " + IntegerToString(GetLastError()));
     }
   else
      return;
   Update();
  }

void Busy(const string text)
  {
   g_busy = text;
   g_busy_until = GetTickCount64() + 6000;
  }

bool Send(const string nr, const string way)
  {
   string temp = DIR + "auftrag_" + nr + ".tmp", file = DIR + "auftrag_" + nr + ".csv";
   int h = FileOpen(temp, FILE_WRITE | FILE_TXT | FILE_ANSI | FILE_COMMON);
   if(h == INVALID_HANDLE)
      return(false);
   FileWriteString(h, IntegerToString((long)TimeGMT()) + ";" + nr + ";" + way);
   FileClose(h);
   return(FileMove(temp, FILE_COMMON, file, FILE_COMMON | FILE_REWRITE));   // erst fertig schreiben, dann umbenennen
  }

void Common(const string id, const int x, const int y)
  {
   ObjectSetInteger(0, id, OBJPROP_CORNER, CORNER_LEFT_UPPER);
   ObjectSetInteger(0, id, OBJPROP_XDISTANCE, x);
   ObjectSetInteger(0, id, OBJPROP_YDISTANCE, y);
   ObjectSetInteger(0, id, OBJPROP_SELECTABLE, false);
   ObjectSetInteger(0, id, OBJPROP_HIDDEN, true);
   ObjectSetInteger(0, id, OBJPROP_BACK, false);
  }

void Box(const string name, const int x, const int y, const int w, const int h, const color back, const color edge)
  {
   string id = PRE + name;
   ObjectCreate(0, id, OBJ_RECTANGLE_LABEL, 0, 0, 0);
   Common(id, x, y);
   ObjectSetInteger(0, id, OBJPROP_XSIZE, w);
   ObjectSetInteger(0, id, OBJPROP_YSIZE, h);
   ObjectSetInteger(0, id, OBJPROP_BGCOLOR, back);
   ObjectSetInteger(0, id, OBJPROP_BORDER_TYPE, BORDER_FLAT);
   ObjectSetInteger(0, id, OBJPROP_COLOR, edge);
  }

void Text(const string name, const int x, const int y, const string text, const color c, const int size, const bool bold)
  {
   string id = PRE + name;
   ObjectCreate(0, id, OBJ_LABEL, 0, 0, 0);
   Common(id, x, y);
   ObjectSetString(0, id, OBJPROP_TEXT, text == "" ? " " : text);
   ObjectSetString(0, id, OBJPROP_FONT, bold ? "Segoe UI Semibold" : "Segoe UI");
   ObjectSetInteger(0, id, OBJPROP_FONTSIZE, size);
   ObjectSetInteger(0, id, OBJPROP_COLOR, c);
  }

void Button(const string name, const int x, const int y, const int w, const int h, const string text, const color back, const color front, const string tip)
  {
   string id = PRE + name;
   ObjectCreate(0, id, OBJ_BUTTON, 0, 0, 0);
   Common(id, x, y);
   ObjectSetInteger(0, id, OBJPROP_XSIZE, w);
   ObjectSetInteger(0, id, OBJPROP_YSIZE, h);
   ObjectSetString(0, id, OBJPROP_TEXT, text);
   ObjectSetString(0, id, OBJPROP_FONT, "Segoe UI Semibold");
   ObjectSetInteger(0, id, OBJPROP_FONTSIZE, InpSchrift);
   ObjectSetInteger(0, id, OBJPROP_COLOR, front);
   ObjectSetInteger(0, id, OBJPROP_BGCOLOR, back);
   ObjectSetInteger(0, id, OBJPROP_BORDER_COLOR, C'212,160,23');
   ObjectSetString(0, id, OBJPROP_TOOLTIP, tip);
  }
//+------------------------------------------------------------------+
