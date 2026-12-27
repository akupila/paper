import puppeteer from 'puppeteer-core';
const b = await puppeteer.launch({ executablePath:'/Applications/Google Chrome.app/Contents/MacOS/Google Chrome', headless:true, args:['--enable-unsafe-webgpu','--use-angle=metal'] });
const p = await b.newPage(); await p.goto('chrome://version');
await p.goto('https://example.com');
console.log(await p.evaluate(async()=>{ const a=await navigator.gpu?.requestAdapter({powerPreference:'high-performance'}); if(!a) return 'no adapter'; const l=a.limits; return JSON.stringify({ua:navigator.userAgent,vendor:a.info.vendor,arch:a.info.architecture,fallback:a.info.isFallbackAdapter,features:[...a.features],sb:l.maxStorageBufferBindingSize,sbs:l.maxStorageBuffersPerShaderStage,tex:l.maxTextureDimension2D,t3:l.maxTextureDimension3D,st:l.maxSampledTexturesPerShaderStage,stt:l.maxStorageTexturesPerShaderStage}) }));
await b.close();
