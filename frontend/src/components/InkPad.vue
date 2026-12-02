<template><canvas ref="pad" width="900" height="450" aria-label="手写区" @pointerdown="start" @pointermove="move" @pointerup="end" @pointercancel="end"/><button @click="clear">清空笔迹</button> <button :disabled="!marked" @click="save">保存手写页</button></template>
<script setup>
import {ref,onMounted} from 'vue'
const emit=defineEmits(['save']),pad=ref(null),marked=ref(false)
let active=null
function clear(){const c=pad.value.getContext('2d');c.fillStyle='white';c.fillRect(0,0,900,450);marked.value=false}
function point(e){const r=pad.value.getBoundingClientRect();return [(e.clientX-r.left)*900/r.width,(e.clientY-r.top)*450/r.height]}
function start(e){if(active!==null)return;active=e.pointerId;pad.value.setPointerCapture(active);const c=pad.value.getContext('2d');c.beginPath();c.moveTo(...point(e));c.lineCap='round';c.strokeStyle='#17231e';marked.value=true}
function move(e){if(e.pointerId!==active)return;const c=pad.value.getContext('2d');c.lineWidth=e.pointerType==='pen'?2+e.pressure*5:4;c.lineTo(...point(e));c.stroke();c.beginPath();c.moveTo(...point(e))}
function end(){active=null}
function save(){pad.value.toBlob(blob=>{if(blob)emit('save',new File([blob],'手写笔记.png',{type:'image/png'}))},'image/png')}
onMounted(clear)
</script>
<style scoped>canvas{background:white;display:block;width:100%;touch-action:none;border:1px solid #999;border-radius:6px;margin-bottom:8px}</style>
