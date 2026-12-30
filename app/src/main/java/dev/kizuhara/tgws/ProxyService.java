package dev.kizuhara.tgws;

import android.app.*;
import android.content.*;
import android.content.pm.ServiceInfo;
import android.os.*;
import com.chaquo.python.PyObject;
import com.chaquo.python.Python;
import com.chaquo.python.android.AndroidPlatform;
import java.security.SecureRandom;
import java.text.SimpleDateFormat;
import java.util.ArrayDeque;
import java.util.Date;
import java.util.Locale;
import java.util.concurrent.Executors;
import java.util.concurrent.ScheduledExecutorService;
import java.util.concurrent.TimeUnit;

public final class ProxyService extends Service {
    static final String START="dev.kizuhara.tgws.START", STOP="dev.kizuhara.tgws.STOP";
    private static final String CHANNEL="proxy", PREFS="local-proxy";
    private static final int NOTICE=1443;
    static volatile String state="idle", detail="";
    private static volatile String diagnostics="Счетчики появятся после запуска.";
    static String diagnostics(){return diagnostics;}
    private static final ArrayDeque<String> events=new ArrayDeque<>();
    private final Handler main=new Handler(Looper.getMainLooper());
    private volatile boolean stopping, destroyed;
    private volatile PyObject bridge;
    private Thread worker;
    private ScheduledExecutorService sampler;

    // Keep JNI/Python calls off Android's main thread. The UI only reads a cached,
    // immutable snapshot. The bridge exposes fixed diagnostic labels/counters.
    private synchronized void sampleDiagnostics(PyObject b,boolean last) {
        if(b==null || destroyed || (!last && b!=bridge))return;
        try(PyObject snapshot=b.callAttr("diagnostics")) {
            if(snapshot!=null && !destroyed){
                String value=snapshot.toJava(String.class);
                if(!destroyed && value!=null && !value.isEmpty() && value.length()<=3000)diagnostics=value;
            }
        } catch(RuntimeException|LinkageError ignored){
            // Preserve the last successful snapshot. Never surface Python tracebacks.
        }
    }
    private void startSampler(){
        if(sampler!=null)return;
        sampler=Executors.newSingleThreadScheduledExecutor(r->new Thread(r,"Kizu-TG-Diagnostics"));
        sampler.scheduleWithFixedDelay(()->sampleDiagnostics(bridge,false),0,1000,TimeUnit.MILLISECONDS);
    }
    private void stopSampler(){
        if(sampler!=null){sampler.shutdownNow();sampler=null;}
    }

    static synchronized String secret(Context c){
        SharedPreferences p=c.getSharedPreferences(PREFS, MODE_PRIVATE);
        String s=p.getString("secret",null);
        if(s!=null && s.matches("[a-f0-9]{32}")) return s;
        byte[] raw=new byte[16];new SecureRandom().nextBytes(raw);
        StringBuilder b=new StringBuilder(32);
        for(byte v:raw){b.append(Character.forDigit((v & 255) >>> 4,16));b.append(Character.forDigit(v & 15,16));}
        s=b.toString();p.edit().putString("secret",s).apply();return s;
    }
    static String link(Context c){return "tg://proxy?server=127.0.0.1&port=1443&secret=dd"+secret(c);}
    private static synchronized void update(String s,String message){
        detail=message;state=s;
        String t=new SimpleDateFormat("HH:mm:ss", Locale.ROOT).format(new Date());
        if(events.size()==5)events.removeFirst();events.addLast(t+"   "+message);
    }
    static synchronized String log(){
        if(events.isEmpty())return "Событий пока нет.";
        return android.text.TextUtils.join("\n",events);
    }

    private Notification notice(String line){
        Notification.Builder b=Build.VERSION.SDK_INT>=26?new Notification.Builder(this,CHANNEL):new Notification.Builder(this);
        PendingIntent open=PendingIntent.getActivity(this,0,new Intent(this,MainActivity.class),PendingIntent.FLAG_IMMUTABLE|PendingIntent.FLAG_UPDATE_CURRENT);
        PendingIntent halt=PendingIntent.getService(this,1,new Intent(this,ProxyService.class).setAction(STOP),PendingIntent.FLAG_IMMUTABLE|PendingIntent.FLAG_UPDATE_CURRENT);
        return b.setSmallIcon(R.drawable.ic_notify).setContentTitle("Kizu TG Proxy").setContentText(line)
            .setContentIntent(open).setOngoing(true).setOnlyAlertOnce(true).setShowWhen(false)
            .setVisibility(Notification.VISIBILITY_SECRET)
            .addAction(new Notification.Action.Builder((android.graphics.drawable.Icon)null,"Остановить",halt).build()).build();
    }
    @Override public void onCreate(){
        super.onCreate();
        if(Build.VERSION.SDK_INT>=26){
            NotificationChannel ch=new NotificationChannel(CHANNEL,"Локальный прокси",NotificationManager.IMPORTANCE_LOW);
            ch.setShowBadge(false);getSystemService(NotificationManager.class).createNotificationChannel(ch);
        }
    }
    @Override public int onStartCommand(Intent intent,int flags,int startId){
        if(intent==null || !START.equals(intent.getAction())){
            if(worker!=null){
                if(!stopping){stopping=true;update("stopping","Остановка");}
                signalStop();
            }else stopSelf();
            return START_NOT_STICKY;
        }
        if(worker!=null)return START_NOT_STICKY;
        try{
            Notification n=notice("Запускается");
            if(Build.VERSION.SDK_INT>=34)startForeground(NOTICE,n,ServiceInfo.FOREGROUND_SERVICE_TYPE_SPECIAL_USE);else startForeground(NOTICE,n);
        }catch(RuntimeException e){
            update("failed","Android не разрешил фоновую службу.");stopSelf();return START_NOT_STICKY;
        }
        stopping=false;diagnostics="Ожидаем счетчики нового запуска.";
        update("starting","Запуск службы");
        worker=new Thread(this::engineLoop,"Kizu-TG-Engine");
        worker.start();
        return START_NOT_STICKY;
    }
    // Chaquopy invokes this public object after the Python listener has successfully bound.
    public final class Callbacks {
        public boolean cancelled(){return stopping||destroyed;}
        public void ready(){
            main.post(()->{
                if(stopping || destroyed){signalStop();return;}
                update("ready","Слушает 127.0.0.1:1443");
                startSampler();
                getSystemService(NotificationManager.class).notify(NOTICE,notice("Запущен для Telegram"));
            });
        }
    }
    private void engineLoop(){
        String failure=null;
        try{
            if(!Python.isStarted())Python.start(new AndroidPlatform(getApplicationContext()));
            PyObject b=Python.getInstance().getModule("tgbridge");
            bridge=b;
            if(!stopping) {
                b.callAttr("run",secret(this),new Callbacks());
            }
        }catch(RuntimeException|LinkageError e){
            // Do not log PyException: messages and tracebacks may contain connection data.
            failure="Не удалось запустить прокси. Проверь, свободен ли порт 1443.";
        }finally{
            PyObject finished=bridge;bridge=null;sampleDiagnostics(finished,true);final String reason=failure;
            main.post(()->finishWorker(reason));
        }
    }
    private void signalStop(){
        final PyObject b=bridge;
        if(b==null)return;
        new Thread(()->{
            try{b.callAttr("stop");}
            catch(RuntimeException ignored){ /* No raw tracebacks: may contain connection data. */ }
        },"Kizu-TG-Stop").start();
    }
    private void finishWorker(String why){
        worker=null;
        stopSampler();
        if(destroyed)return;
        if(stopping)update("idle","Прокси остановлен");
        else update("failed",why!=null?why:"Служба неожиданно завершилась.");
        stopForeground(STOP_FOREGROUND_REMOVE);stopSelf();
    }
    @Override public void onDestroy(){
        destroyed=true;stopping=true;stopSampler();signalStop();
        if(!"failed".equals(state)&&!"idle".equals(state))update("idle","Служба остановлена Android");
        super.onDestroy();
    }
    @Override public IBinder onBind(Intent intent){return null;}
}
