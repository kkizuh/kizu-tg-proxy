package dev.kizuhara.tgws;

import android.Manifest;
import android.app.Activity;
import android.content.*;
import android.content.pm.PackageManager;
import android.content.res.ColorStateList;
import android.graphics.Color;
import android.graphics.Typeface;
import android.graphics.drawable.GradientDrawable;
import android.graphics.drawable.RippleDrawable;
import android.graphics.drawable.StateListDrawable;
import android.net.Uri;
import android.os.*;
import android.text.TextUtils;
import android.view.*;
import android.widget.*;
import java.util.Locale;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

/** Native, on-device instrument panel. All live values come from the service. */
public final class MainActivity extends Activity {
    private static final int BG=0xff151411, SURFACE=0xff211f1b, ELEVATED=0xff2a2723;
    private static final int INK=0xff211e19, TEXT=0xfff4f0e7, MUTED=0xffbcb5a9;
    private static final int BORDER=0xff695f54, DIVIDER=0xff3f3932;
    private static final int GREEN=0xffa6d9aa, WARNING=0xffffce87;
    private static final Typeface MEDIUM=Typeface.create("sans-serif-medium",Typeface.NORMAL);
    private static final Typeface MONO=Typeface.create("monospace",Typeface.NORMAL);
    private static final int PRIMARY=0, SECONDARY=1, GHOST=2;

    private TextView status, description, indicator, diagHeader, diag, log;
    private TextView tcpMetric, wssMetric, trafficMetric, routeNote;
    private LinearLayout details;
    private View dot;
    private Button toggle, open, copy, expand, copyDiag;
    private boolean expanded;
    private int toggleStyle=-1, lastSignalColor;
    private String pendingFrom;
    private long pendingUntil;
    private final Handler h=new Handler(Looper.getMainLooper());
    private final Runnable tick=new Runnable() {
        public void run(){render();h.postDelayed(this,600);}
    };

    // The core emits a fixed Russian snapshot. Match complete lines only, and
    // show "—" on unknown/missing data. Always preserve the unparsed diagnostics.
    private static final Pattern TCP=Pattern.compile("^Локальные TCP: ([0-9]{1,19}) \\(активных: ([0-9]{1,19})\\)$",Pattern.MULTILINE);
    private static final Pattern WSS=Pattern.compile("^WSS: открыто ([0-9]{1,19}), нет маршрута ([0-9]{1,19})$",Pattern.MULTILINE);
    private static final Pattern TRAFFIC=Pattern.compile("^Трафик: к серверу ([0-9]{1,19}) Б, к клиенту ([0-9]{1,19}) Б$",Pattern.MULTILINE);
    private static Long readCounter(String snapshot,Pattern p,int group){
        Matcher m=p.matcher(snapshot);
        if(!m.find())return null;
        try{return Long.valueOf(m.group(group));}catch(NumberFormatException e){return null;}
    }
    private static String displayCount(Long n){
        if(n==null)return "—";
        if(n<10000)return Long.toString(n);
        String[] units={""," тыс."," млн"," млрд"," трлн"," квадрлн"," квинтлн"};
        double val=n;int i=0;
        while(val>=1000&&i<units.length-1){val/=1000;i++;}
        return String.format(Locale.ROOT,"%.1f",val)+units[i];
    }
    private static String displayBytes(Long n){
        if(n==null)return "—";
        if(n<1024)return n+" Б";
        double val=n;String[] units={"Б","КиБ","МиБ","ГиБ","ТиБ","ПиБ","ЭиБ"};int i=0;
        while(val>=1024&&i<units.length-1){val/=1024;i++;}
        return String.format(Locale.ROOT,"%.1f %s",val,units[i]);
    }

    private int dp(int n){return Math.round(getResources().getDisplayMetrics().density*n);}
    private GradientDrawable shape(int color,int radius,int border){
        GradientDrawable g=new GradientDrawable();g.setColor(color);g.setCornerRadius(dp(radius));if(border!=0)g.setStroke(dp(1),border);return g;
    }
    private LinearLayout.LayoutParams lp(int top){
        LinearLayout.LayoutParams p=new LinearLayout.LayoutParams(-1,-2);p.topMargin=dp(top);return p;
    }
    private LinearLayout column(){
        LinearLayout l=new LinearLayout(this);l.setOrientation(LinearLayout.VERTICAL);return l;
    }
    private TextView text(LinearLayout parent,String value,int size,int color,int margin,Typeface face){
        TextView t=new TextView(this);
        t.setText(value);t.setTextColor(color);t.setTextSize(size);t.setTypeface(face);
        parent.addView(t,lp(margin));return t;
    }
    private TextView section(LinearLayout parent,String value,int margin){
        TextView t=text(parent,value,12,MUTED,margin,MEDIUM);t.setLetterSpacing(.15f);
        if(Build.VERSION.SDK_INT>=28)t.setAccessibilityHeading(true);return t;
    }
    private void separator(LinearLayout parent,int top){
        View line=new View(this);line.setBackgroundColor(DIVIDER);
        LinearLayout.LayoutParams p=new LinearLayout.LayoutParams(-1,dp(1));p.topMargin=dp(top);
        parent.addView(line,p);
    }
    private void setButtonStyle(Button b,int style){
        int fill=style==PRIMARY?TEXT:(style==SECONDARY?ELEVATED:Color.TRANSPARENT);
        int stroke=style==SECONDARY?BORDER:0;
        StateListDrawable container=new StateListDrawable();
        container.addState(new int[]{-android.R.attr.state_enabled},shape(style==GHOST?Color.TRANSPARENT:SURFACE,14,style==SECONDARY?DIVIDER:0));
        container.addState(new int[0],shape(fill,14,stroke));
        b.setBackgroundTintList(null);
        b.setBackground(new RippleDrawable(ColorStateList.valueOf(style==PRIMARY?0x33211e19:0x33ffffff),
                container,shape(Color.WHITE,14,0)));
        b.setTextColor(new ColorStateList(new int[][]{new int[]{-android.R.attr.state_enabled},new int[0]},
                new int[]{0xffa49b8e,style==PRIMARY?INK:TEXT}));
    }
    private Button button(LinearLayout parent,String title,int style,int top,View.OnClickListener action){
        Button b=new Button(this);
        b.setText(title);b.setAllCaps(false);b.setTextSize(15);b.setTypeface(MEDIUM);
        b.setLetterSpacing(0);
        b.setMinWidth(0);b.setMinimumWidth(0);b.setMinHeight(dp(52));b.setMinimumHeight(dp(52));
        b.setGravity(Gravity.CENTER);b.setPadding(dp(12),dp(10),dp(12),dp(10));
        b.setOnClickListener(action);setButtonStyle(b,style);parent.addView(b,lp(top));return b;
    }
    private TextView metric(LinearLayout row,String title){
        LinearLayout slot=column();
        slot.setPadding(dp(12),dp(12),dp(4),dp(12));
        row.addView(slot,new LinearLayout.LayoutParams(0,-2,1));
        text(slot,title,13,MUTED,0,MEDIUM);
        TextView v=text(slot,"—",24,TEXT,6,MONO);
        v.setBreakStrategy(android.text.Layout.BREAK_STRATEGY_BALANCED);
        return v;
    }
    private void metricDivider(LinearLayout row){
        View line=new View(this);line.setBackgroundColor(DIVIDER);
        LinearLayout.LayoutParams p=new LinearLayout.LayoutParams(dp(1),-1);p.topMargin=dp(12);p.bottomMargin=dp(12);row.addView(line,p);
    }
    private void updateText(TextView view,CharSequence value){
        if(!TextUtils.equals(view.getText(),value))view.setText(value);
    }

    @Override public void onCreate(Bundle saved){
        super.onCreate(saved);
        expanded=saved!=null&&saved.getBoolean("details");
        ScrollView scroll=new ScrollView(this);
        scroll.setFillViewport(true);scroll.setBackgroundColor(BG);
        // Android 15/target 35 enforces edge-to-edge. Account for cutouts and both bars.
        if(Build.VERSION.SDK_INT>=35)scroll.setOnApplyWindowInsetsListener((v,i)->{
            android.graphics.Insets in=i.getInsets(WindowInsets.Type.systemBars()|WindowInsets.Type.displayCutout());
            v.setPadding(in.left,in.top,in.right,in.bottom);return i;
        });
        FrameLayout host=new FrameLayout(this);
        scroll.addView(host);
        LinearLayout body=column();
        body.setPadding(dp(22),dp(22),dp(22),dp(28));
        int max=getResources().getConfiguration().screenWidthDp>=600?dp(560):-1;
        host.addView(body,new FrameLayout.LayoutParams(max,-2,Gravity.TOP|Gravity.CENTER_HORIZONTAL));
        setContentView(scroll);
        if(Build.VERSION.SDK_INT>=35)scroll.requestApplyInsets();

        TextView brand=text(body,"KIZU / MTProto",12,MUTED,0,MEDIUM);brand.setLetterSpacing(.16f);
        LinearLayout titleRow=new LinearLayout(this);
        titleRow.setGravity(Gravity.CENTER_VERTICAL);titleRow.setOrientation(LinearLayout.HORIZONTAL);body.addView(titleRow,lp(5));
        TextView title=new TextView(this);
        title.setText("TG Proxy");title.setTextSize(36);title.setTypeface(MEDIUM);title.setTextColor(TEXT);
        titleRow.addView(title,new LinearLayout.LayoutParams(0,-2,1));
        text(body,"Локальный прокси для Telegram",14,MUTED,1,Typeface.DEFAULT);

        // Only one focal panel: local service state and controls, not a wall of cards.
        LinearLayout hero=column();
        hero.setPadding(dp(18),dp(15),dp(18),dp(14));
        hero.setBackground(shape(SURFACE,20,DIVIDER));
        body.addView(hero,lp(22));
        LinearLayout eyebrow=new LinearLayout(this);
        eyebrow.setGravity(Gravity.CENTER_VERTICAL);
        hero.addView(eyebrow,lp(0));
        dot=new View(this);dot.setBackground(shape(MUTED,8,0));
        LinearLayout.LayoutParams dotLp=new LinearLayout.LayoutParams(dp(9),dp(9));dotLp.rightMargin=dp(9);eyebrow.addView(dot,dotLp);
        indicator=new TextView(this);indicator.setTextColor(MUTED);indicator.setTextSize(12);indicator.setTypeface(MEDIUM);indicator.setLetterSpacing(.10f);
        eyebrow.addView(indicator,new LinearLayout.LayoutParams(-1,-2));
        status=text(hero,"",30,TEXT,7,MEDIUM);
        status.setAccessibilityLiveRegion(View.ACCESSIBILITY_LIVE_REGION_POLITE);
        description=text(hero,"",15,MUTED,4,Typeface.DEFAULT);
        TextView addr=text(hero,"127.0.0.1 : 1443",14,MUTED,10,MONO);
        addr.setContentDescription("Локальный адрес 127.0.0.1, порт 1443");
        toggle=button(hero,"Запустить прокси",PRIMARY,16,v->operate());toggleStyle=PRIMARY;
        open=button(hero,"Открыть Telegram",SECONDARY,8,v->openTelegram());
        copy=button(hero,"Копировать ссылку",GHOST,0,v->copyLink());

        // A single, divided numeric rail. Labels explain all values as session totals.
        section(body,"СИГНАЛ / СЕССИЯ",24);
        diagHeader=text(body,"",14,MUTED,4,Typeface.DEFAULT);
        LinearLayout rail=new LinearLayout(this);
        rail.setOrientation(LinearLayout.HORIZONTAL);rail.setGravity(Gravity.TOP);
        body.addView(rail,lp(7));
        // Large accessibility text and narrow displays get a vertical layout.
        boolean stacked=getResources().getConfiguration().fontScale>=1.35f||getResources().getConfiguration().screenWidthDp<350;
        if(stacked){
            rail.setOrientation(LinearLayout.VERTICAL);
            tcpMetric=metricStacked(rail,"TCP / локально");
            separator(rail,0);wssMetric=metricStacked(rail,"WSS / открыто");
            separator(rail,0);trafficMetric=metricStacked(rail,"Клиенту / данные");
        }else{
            tcpMetric=metric(rail,"TCP\nлокально");metricDivider(rail);
            wssMetric=metric(rail,"WSS\nоткрыто");metricDivider(rail);
            trafficMetric=metric(rail,"Клиенту\nданные");
        }
        rail.setBackground(shape(ELEVATED,14,0));
        routeNote=text(body,"",14,MUTED,9,Typeface.DEFAULT);
        separator(body,20);

        section(body,"ДИАГНОСТИКА",20);
        text(body,"Счётчики относятся к текущему или последнему запуску. Ссылка и секрет не попадут в отчёт.",14,MUTED,4,Typeface.DEFAULT);
        copyDiag=button(body,"Копировать диагностику",SECONDARY,12,v->copyDiagnostics());
        expand=button(body,"Показать детали и события",GHOST,0,v->setExpanded(!expanded));
        details=column();body.addView(details,lp(6));
        diag=text(details,"",13,TEXT,0,Typeface.DEFAULT);diag.setLineSpacing(dp(2),1);
        separator(details,16);
        section(details,"ПОСЛЕДНИЕ СОБЫТИЯ",16);
        log=text(details,"",13,MUTED,6,MONO);
        separator(body,17);
        text(body,"Прокси не является системным VPN. Другие приложения работают как раньше.",13,MUTED,14,Typeface.DEFAULT);
        setExpanded(expanded);
        render();
    }

    private TextView metricStacked(LinearLayout parent,String title){
        LinearLayout row=column();row.setPadding(dp(14),dp(10),dp(14),dp(10));parent.addView(row,lp(0));
        text(row,title,14,MUTED,0,MEDIUM);
        return text(row,"—",26,TEXT,4,MONO);
    }
    private void setExpanded(boolean value){
        expanded=value;details.setVisibility(value?View.VISIBLE:View.GONE);
        expand.setText(value?"Скрыть детали и события":"Показать детали и события");
        if(Build.VERSION.SDK_INT>=30)expand.setStateDescription(value?"Развёрнуто":"Свёрнуто");
    }
    @Override protected void onSaveInstanceState(Bundle out){out.putBoolean("details",expanded);super.onSaveInstanceState(out);}
    @Override protected void onResume(){super.onResume();h.removeCallbacks(tick);h.post(tick);}
    @Override protected void onPause(){h.removeCallbacks(tick);super.onPause();}

    private void operate(){
        String s=ProxyService.state;
        if("stopping".equals(s)||pendingFrom!=null&&s.equals(pendingFrom)&&SystemClock.elapsedRealtime()<pendingUntil)return;
        try {
            if("ready".equals(s)||"starting".equals(s)){
                startService(new Intent(this,ProxyService.class).setAction(ProxyService.STOP));
                pendingFrom=s;pendingUntil=SystemClock.elapsedRealtime()+3500;render();return;
            }
            Intent i=new Intent(this,ProxyService.class).setAction(ProxyService.START);
            if(Build.VERSION.SDK_INT>=26)startForegroundService(i);else startService(i);
            pendingFrom=s;pendingUntil=SystemClock.elapsedRealtime()+3500;render();
            if(Build.VERSION.SDK_INT>=33&&checkSelfPermission(Manifest.permission.POST_NOTIFICATIONS)!=PackageManager.PERMISSION_GRANTED
                    &&!getPreferences(MODE_PRIVATE).getBoolean("asked-notifications",false)){
                getPreferences(MODE_PRIVATE).edit().putBoolean("asked-notifications",true).apply();
                requestPermissions(new String[]{Manifest.permission.POST_NOTIFICATIONS},13);
            }
        }catch(RuntimeException e){
            pendingFrom=null;render();
            Toast.makeText(this,"Android не разрешил запуск службы",Toast.LENGTH_LONG).show();
        }
    }

    private static final String[] TG_PACKAGES={"org.telegram.messenger","org.telegram.messenger.web","org.thunderdog.challegram","org.telegram.messenger.beta"};
    private void openTelegram(){
        if(!"ready".equals(ProxyService.state))return;
        Uri uri=Uri.parse(ProxyService.link(this));
        Intent intent=new Intent(Intent.ACTION_VIEW,uri);
        for(String pkg:TG_PACKAGES){
            try{startActivity(new Intent(intent).setPackage(pkg));return;}
            catch(ActivityNotFoundException|SecurityException ignored){}
        }
        Toast.makeText(this,"Не найден Telegram. Скопируй ссылку и открой её в своём клиенте.",Toast.LENGTH_LONG).show();
    }
    private void copyLink(){
        if(!"ready".equals(ProxyService.state))return;
        copyText("Локальная ссылка Telegram",ProxyService.link(this),true);
    }
    private void copyDiagnostics(){
        render(); // copy the entire displayed raw snapshot, not abbreviated metrics
        String snapshot="Kizu TG Proxy 1.0 • Android "+Build.VERSION.RELEASE+"\n"
                +status.getText()+"\n"+diagHeader.getText()+"\n"+diag.getText()+"\n\nСобытия:\n"+log.getText();
        copyText("Диагностика Kizu TG Proxy",snapshot,false);
    }
    private void copyText(String title,String value,boolean sensitive){
        ClipData data=ClipData.newPlainText(title,value);
        if(sensitive&&Build.VERSION.SDK_INT>=33){
            PersistableBundle meta=new PersistableBundle();meta.putBoolean(ClipDescription.EXTRA_IS_SENSITIVE,true);
            data.getDescription().setExtras(meta);
        }
        ClipboardManager clipboard=getSystemService(ClipboardManager.class);
        if(clipboard==null){Toast.makeText(this,"Буфер обмена недоступен",Toast.LENGTH_SHORT).show();return;}
        try{clipboard.setPrimaryClip(data);}
        catch(SecurityException ex){Toast.makeText(this,"Android не дал доступ к буферу обмена",Toast.LENGTH_SHORT).show();return;}
        if(Build.VERSION.SDK_INT<33)Toast.makeText(this,"Скопировано",Toast.LENGTH_SHORT).show();
    }

    private void render(){
        String s=ProxyService.state;
        boolean ready="ready".equals(s),starting="starting".equals(s),stopping="stopping".equals(s),failed="failed".equals(s);
        if(pendingFrom!=null&&(!pendingFrom.equals(s)||SystemClock.elapsedRealtime()>=pendingUntil))pendingFrom=null;
        boolean pending=pendingFrom!=null;
        String display=ready?"Порт открыт":starting?"Запускается…":stopping?"Останавливается…":failed?"Не запущен":"Остановлен";
        updateText(status,display);
        int signalColor=ready?GREEN:failed?WARNING:MUTED;
        if(lastSignalColor!=signalColor){
            indicator.setTextColor(signalColor);dot.setBackground(shape(signalColor,8,0));lastSignalColor=signalColor;
        }
        updateText(indicator,ready?"ЛОКАЛЬНАЯ СЛУЖБА ГОТОВА":starting?"ЗАПУСК СЛУЖБЫ":stopping?"ОСТАНОВКА СЛУЖБЫ":failed?"ОШИБКА СЛУЖБЫ":"ЛОКАЛЬНАЯ СЛУЖБА");
        String detail=ready?"Локальный слушатель работает. Связь с Telegram пока не подтверждена."
                :starting?"Открываем локальный порт. Запуск можно отменить."
                :stopping?"Закрываем соединения."
                :failed?ProxyService.detail:"Порт закрыт. Запусти службу, затем добавь прокси в Telegram.";
        updateText(description,detail);
        description.setTextColor(failed?WARNING:MUTED);
        updateText(toggle,pending?"Запрос отправлен…":ready||starting?"Остановить прокси":stopping?"Остановка…":"Запустить прокси");
        int style=ready||starting||stopping?SECONDARY:PRIMARY;
        if(toggleStyle!=style){setButtonStyle(toggle,style);toggleStyle=style;}
        toggle.setEnabled(!stopping&&!pending);
        open.setEnabled(ready&&!pending);copy.setEnabled(ready&&!pending);

        String snapshot=ProxyService.diagnostics();
        if(snapshot==null)snapshot="Счётчики пока недоступны.";
        String raw=snapshot; // no raw network/address/secret is supplied by the core
        String title=starting?"Подготовка нового запуска":ready||stopping?"Текущий запуск":"Последний снимок (если был запуск)";
        updateText(diagHeader,title);updateText(diag,raw);updateText(log,ProxyService.log());
        // Never show counters from a preceding run as live during startup.
        Long tcp=starting?null:readCounter(raw,TCP,1);
        Long wss=starting?null:readCounter(raw,WSS,1);
        Long noRoute=starting?null:readCounter(raw,WSS,2);
        Long received=starting?null:readCounter(raw,TRAFFIC,2);
        updateText(tcpMetric,displayCount(tcp));updateText(wssMetric,displayCount(wss));updateText(trafficMetric,displayBytes(received));
        wssMetric.setTextColor(ready&&wss!=null&&wss>0?GREEN:TEXT);
        String note;
        int noteColor=MUTED;
        if(ready&&wss!=null&&wss>0&&noRoute!=null&&noRoute>0){
            note="WSS открывался: "+displayCount(wss)+". Сессии без маршрута: "+displayCount(noRoute)+". Доставку проверяет Telegram.";
            noteColor=WARNING;
        }else if(ready&&wss!=null&&wss>0){
            note="WSS открывался в этом запуске. Это не гарантия доставки сообщений.";
        }else if(ready&&noRoute!=null&&noRoute>0){
            note="Есть сессии без маршрута WSS. Детали ошибок в диагностике.";
            noteColor=WARNING;
        }else if(ready){
            note="Успешного WSS пока не зафиксировано. Открой Telegram и проверь подключение.";
        }else{
            note="TCP, WSS и данные – отдельные показатели. Нет данных не означает ошибку.";
        }
        routeNote.setTextColor(noteColor);updateText(routeNote,note);
    }
}
