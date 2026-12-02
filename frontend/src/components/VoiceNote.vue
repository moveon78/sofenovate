<template><section v-if="supported"><label v-if="Speech"><input type="checkbox" v-model="transcribe" :disabled="active">启用浏览器转写（音频可能交由浏览器的语音服务处理）</label><button type="button" @click="active?stop():start()">{{active?'结束并导入':'授权麦克风并录音'}}</button><small role="status">{{status}}</small></section><p v-else>当前浏览器未提供安全录音接口。</p></template>
<script setup>
import {onBeforeUnmount,ref} from 'vue'
const emit=defineEmits(['capture'])
const supported=Boolean(navigator.mediaDevices?.getUserMedia && window.MediaRecorder)
const Speech=window.SpeechRecognition||window.webkitSpeechRecognition
const transcribe=ref(false),active=ref(false),status=ref('')
let recorder,stream,recognizer,timer,disposed=false
function release(){stream?.getTracks().forEach(track=>track.stop());clearTimeout(timer)}
function stop(){if(recorder?.state==='recording')recorder.stop();try{recognizer?.stop()}catch{}}
async function start(){
  if(active.value)return
  active.value=true
  try{
    stream=await navigator.mediaDevices.getUserMedia({audio:true})
    if(disposed){release();return}
    const mime=['audio/webm;codecs=opus','audio/ogg;codecs=opus'].find(t=>MediaRecorder.isTypeSupported(t))
    if(!mime)throw Error('浏览器不支持 WebM 或 Ogg 录音')
    recorder=new MediaRecorder(stream,{mimeType:mime,audioBitsPerSecond:48000});let chunks=[],words=[]
    recorder.ondataavailable=e=>{if(e.data.size)chunks.push(e.data)}
    recorder.onstop=()=>{release();active.value=false;if(disposed)return
      const name=mime.includes('webm')?'录音.webm':'录音.ogg'
      emit('capture',new File(chunks,name,{type:mime}),words.join(' '));status.value='录音结束，请校对转写或补录。'}
    recorder.start();timer=setTimeout(stop,120000);status.value='正在录音，最多两分钟'
    if(transcribe.value && Speech){try{recognizer=new Speech();recognizer.lang='zh-CN';recognizer.continuous=true
      recognizer.onresult=e=>{for(let i=e.resultIndex;i<e.results.length;i++)if(e.results[i].isFinal)words.push(e.results[i][0].transcript)}
      recognizer.onerror=()=>{status.value='语音服务不可用，录音仍在继续'};recognizer.start()}catch{status.value='转写不可用，录音仍在继续'}}
  }catch(e){release();active.value=false;status.value=e.message}
}
onBeforeUnmount(()=>{disposed=true;stop();release()})
</script>
