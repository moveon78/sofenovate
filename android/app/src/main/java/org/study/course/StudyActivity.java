package org.study.course;

import android.Manifest;
import android.app.*;
import android.content.pm.PackageManager;
import android.content.*;
import android.graphics.Bitmap;
import android.net.Uri;
import android.os.Bundle;
import android.provider.MediaStore;
import android.webkit.*;
import android.widget.*;
import androidx.core.content.FileProvider;
import java.io.*;

public final class StudyActivity extends Activity {
    private WebView web;
    private Uri origin, cameraUri;
    private ValueCallback<Uri[]> pending;
    private PermissionRequest pendingAudio;

    private boolean sameOrigin(Uri candidate) {
        return candidate != null && origin.getScheme().equalsIgnoreCase(candidate.getScheme())
            && origin.getAuthority().equalsIgnoreCase(candidate.getAuthority());
    }

    @Override public void onCreate(Bundle state) {
        super.onCreate(state);
        String saved=getPreferences(0).getString("server","");
        if(saved.isEmpty()) configure(); else connect(Uri.parse(saved));
    }

    private void configure() {
        EditText input=new EditText(this);
        input.setSingleLine(); input.setHint("https://学习平台域名");
        input.setText(getPreferences(0).getString("server","http://127.0.0.1:18174"));
        new AlertDialog.Builder(this).setTitle("连接课程手记").setView(input)
            .setPositiveButton("连接",(d,w)->{
                Uri u=Uri.parse(input.getText().toString().trim());
                boolean local="127.0.0.1".equals(u.getHost())||"localhost".equals(u.getHost());
                if(u.getHost()==null || u.getUserInfo()!=null || !("https".equals(u.getScheme()) || local && "http".equals(u.getScheme()))){
                    toast("请输入 HTTPS 站点或本机地址");configure();return;
                }
                getPreferences(0).edit().putString("server",u.toString()).apply();connect(u);
            }).setNegativeButton("关闭",(d,w)->finish()).show();
    }

    private void connect(Uri u) {
        origin=u;web=new WebView(this);setContentView(web);
        web.getSettings().setJavaScriptEnabled(true);
        web.getSettings().setDomStorageEnabled(true);
        web.getSettings().setAllowFileAccess(false);
        web.getSettings().setAllowContentAccess(false);
        web.setWebViewClient(new WebViewClient(){
            @Override public boolean shouldOverrideUrlLoading(WebView view, WebResourceRequest r){
                return !sameOrigin(r.getUrl());
            }
            @Override public void onReceivedError(WebView v,WebResourceRequest r,WebResourceError error){
                if(r.isForMainFrame())new AlertDialog.Builder(StudyActivity.this).setTitle("无法连接学习平台")
                    .setMessage("请确认服务地址和网络连接。").setPositiveButton("重试",(d,w)->web.reload())
                    .setNegativeButton("修改地址",(d,w)->configure()).show();
            }
        });
        web.setWebChromeClient(new WebChromeClient(){
            @Override public void onPermissionRequest(PermissionRequest request) {
                if (!sameOrigin(request.getOrigin()) || pendingAudio != null ||
                    !java.util.Arrays.asList(request.getResources()).contains(PermissionRequest.RESOURCE_AUDIO_CAPTURE)) {
                    request.deny();
                    return;
                }
                if (checkSelfPermission(Manifest.permission.RECORD_AUDIO) == PackageManager.PERMISSION_GRANTED) {
                    request.grant(new String[]{PermissionRequest.RESOURCE_AUDIO_CAPTURE});
                    return;
                }
                pendingAudio = request;
                requestPermissions(new String[]{Manifest.permission.RECORD_AUDIO}, 3);
            }
            @Override public void onPermissionRequestCanceled(PermissionRequest request) {
                if (request == pendingAudio) pendingAudio = null;
            }
            @Override public boolean onShowFileChooser(WebView v,ValueCallback<Uri[]> cb,FileChooserParams params){
                finishPick(null);pending=cb;
                new AlertDialog.Builder(StudyActivity.this).setTitle("采集课堂资料")
                    .setItems(new String[]{"拍摄课堂笔记","原生手写页","选择已有文件"},(d,index)->{
                        if(index==1){drawNote();return;}
                        try {
                            if(index==0){
                                cameraUri=uri(temp(".jpg"));
                                Intent intent=new Intent(MediaStore.ACTION_IMAGE_CAPTURE).putExtra(MediaStore.EXTRA_OUTPUT,cameraUri);
                                intent.setClipData(ClipData.newRawUri("capture",cameraUri));
                                intent.addFlags(Intent.FLAG_GRANT_WRITE_URI_PERMISSION|Intent.FLAG_GRANT_READ_URI_PERMISSION);
                                startActivityForResult(intent,1);
                            }else{
                                Intent i=new Intent(Intent.ACTION_OPEN_DOCUMENT).addCategory(Intent.CATEGORY_OPENABLE).setType("*/*");
                                i.putExtra(Intent.EXTRA_MIME_TYPES,new String[]{"image/*","application/pdf","text/*","audio/*"});
                                startActivityForResult(i,2);
                            }
                        }catch(Exception e){toast("当前设备无法打开采集工具");finishPick(null);}
                    }).setOnCancelListener(d->finishPick(null)).show();return true;
            }
        });
        web.loadUrl(origin.buildUpon().path("/study").clearQuery().fragment(null).build().toString());
    }

    private File temp(String suffix)throws IOException{
        File dir=new File(getCacheDir(),"captures");if(!dir.isDirectory()&&!dir.mkdirs())throw new IOException();
        return File.createTempFile("note-",suffix,dir);
    }
    private Uri uri(File file){return FileProvider.getUriForFile(this,getPackageName()+".capture",file);}
    private void finishPick(Uri u){if(pending!=null){pending.onReceiveValue(u==null?null:new Uri[]{u});pending=null;}}
    private void toast(String message){Toast.makeText(this,message,Toast.LENGTH_SHORT).show();}

    private void drawNote(){
        InkView ink=new InkView(this);
        AlertDialog dialog=new AlertDialog.Builder(this).setTitle("手写课堂笔记").setView(ink)
            .setNegativeButton("取消",(d,w)->finishPick(null)).setNeutralButton("清空",null).setPositiveButton("导入笔迹",null)
            .setOnCancelListener(d->finishPick(null)).create();
        dialog.show();
        dialog.getWindow().setLayout(-1,(int)(getResources().getDisplayMetrics().heightPixels*.83));
        dialog.getButton(-3).setOnClickListener(v->ink.clear());
        dialog.getButton(-1).setOnClickListener(v->{
            if(!ink.marked){toast("请先书写");return;}
            try {File f=temp(".png");try(FileOutputStream out=new FileOutputStream(f)){
                if(!ink.original().compress(Bitmap.CompressFormat.PNG,100,out))throw new IOException();}
                finishPick(uri(f));dialog.dismiss();
            }catch(IOException e){toast("保存失败，请重试");}
        });
    }
    @Override public void onRequestPermissionsResult(int code, String[] permissions, int[] results) {
        super.onRequestPermissionsResult(code, permissions, results);
        if (code != 3 || pendingAudio == null) return;
        PermissionRequest request = pendingAudio;
        pendingAudio = null;
        if (sameOrigin(request.getOrigin()) && results.length > 0 && results[0] == PackageManager.PERMISSION_GRANTED) {
            request.grant(new String[]{PermissionRequest.RESOURCE_AUDIO_CAPTURE});
        } else {
            request.deny();
        }
    }

    @Override protected void onActivityResult(int request,int result,Intent data){
        super.onActivityResult(request,result,data);
        finishPick(result!=RESULT_OK?null:request==1?cameraUri:data!=null?data.getData():null);
        cameraUri=null;
    }
    @Override public void onBackPressed(){if(web!=null && web.canGoBack())web.goBack();else super.onBackPressed();}
}
