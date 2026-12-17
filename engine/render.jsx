(function(P){
var d=null,old=app.userInteractionLevel, where='document',H=P.h,log=[],a,b,c,i,j,k,artNames=[];
function rgb(s){if(!/^#[0-9a-f]{6}$/i.test(s))throw Error('color '+s);var v=new RGBColor(); v.red=parseInt(s.substr(1,2),16);v.green=parseInt(s.substr(3,2),16);v.blue=parseInt(s.substr(5,2),16);return v;}
function fill(q){if(!q.gradient)return rgb(q.fill);var g=d.gradients.add(),arr=q.gradient;g.type=GradientType.LINEAR;while(g.gradientStops.length<arr.length)g.gradientStops.add();for(var z=0;z<arr.length;z++){var stop=g.gradientStops[z];stop.rampPoint=100*z/(arr.length-1);stop.color=rgb(arr[z]);}var v=new GradientColor();v.gradient=g;return v;}
function build(g,q){var o,x=q.x,y=H-q.y,z,pts=[],style,fn;
 if(q.t=='text'){o=d.textFrames.pointText([x,y]);o.contents=q.text;style=o.textRange.characterAttributes;fn='MicrosoftYaHei';if(q.light)fn='MicrosoftYaHeiLight';if(q.bold)fn='MicrosoftYaHei-Bold';if(q.mono)fn='Consolas';style.textFont=app.textFonts.getByName(fn);style.size=q.size;style.fillColor=rgb(q.fill||'#713c29');if(q.targetWidth)style.horizontalScale=100*q.targetWidth/o.width;
 o.textRange.paragraphAttributes.justification=Justification.LEFT;var actualX=x;if(q.align=='center')actualX-=o.width*0.5;else if(q.align=='right')actualX-=o.width;o.translate(actualX-o.left,y-o.anchor[1]);
 }else{if(q.t=='rect'){var r=Math.min(q.r||0,q.w/2,q.h/2);o=r?g.pathItems.roundedRectangle(y,x,q.w,q.h,r,r):g.pathItems.rectangle(y,x,q.w,q.h);}
 else if(q.t=='ellipse'){o=g.pathItems.ellipse(y,x,q.w,q.h);}
 else if(q.t=='path'){o=g.pathItems.add();for(z=0;z<q.points.length;z++)pts.push([q.points[z][0],H-q.points[z][1]]);o.setEntirePath(pts);o.closed=!!q.closed;for(z=0;z<q.points.length;z++){var pt=q.points[z];if(pt.length==6){var pp=o.pathPoints[z];pp.leftDirection=[pt[2],H-pt[3]];pp.rightDirection=[pt[4],H-pt[5]];}}}
 else throw Error('unknown '+q.t);
 o.filled=!!(q.fill||q.gradient);if(o.filled)o.fillColor=fill(q);o.stroked=!!q.stroke;if(q.stroke){o.strokeColor=rgb(q.stroke);o.strokeWidth=q.sw||1;o.strokeCap=StrokeCap.ROUNDENDCAP;o.strokeJoin=StrokeJoin.ROUNDENDJOIN;}if(q.gradient&&q.angle)o.rotate(q.angle,false,false,true,false,Transformation.CENTER);
 }
 if(q.opacity!==undefined)o.opacity=q.opacity;if(o.parent!=g)o.move(g,ElementPlacement.PLACEATBEGINNING);o.name=q.name||q.t;
}
function isArt(name){
 for(var n=0;n<artNames.length;n++)if(artNames[n]===name)return true;
 return false;
}
function png(label){
 var v=new ExportOptionsPNG24(),n,layer,art,show;
 v.antiAliasing=true;v.transparency=(label=='art');v.artBoardClipping=true;
 v.horizontalScale=v.verticalScale=100;
 // Show desired layers before hiding others. Keep an empty layer for blank art.
 var empty=null;
 if(label=='art'&&!artNames.length)empty=d.layers.add();
 for(n=0;n<d.layers.length;n++)d.layers[n].visible=true;
 for(n=0;n<d.layers.length;n++){
  layer=d.layers[n];art=isArt(layer.name);
  show=true;if(label=='native')show=!art;if(label=='art')show=art||!!(empty&&n===0);
  layer.visible=show;
  if(layer.visible!==show)throw Error('layer visibility '+layer.name);
 }
 app.redraw();
 d.exportFile(new File(P.base+'_'+label+'.png'),ExportType.PNG24,v);
 for(n=0;n<d.layers.length;n++)d.layers[n].visible=true;
 if(empty)empty.remove();
}
try{
 app.userInteractionLevel=UserInteractionLevel.DONTDISPLAYALERTS;
 d=app.documents.add(DocumentColorSpace.RGB,P.w,H);
 d.artboards[0].artboardRect=[0,H,P.w,0];d.artboards[0].name=P.source;
 d.layers[0].name='00  画布';var base=d.layers[0].groupItems.add();base.name='纸色';
 build(base,{t:'rect',x:0,y:0,w:P.w,h:H,fill:P.background});
 for(i=0;i<P.sections.length;i++){
  a=P.sections[i];var l=d.layers.add();l.name=a.name;d.activeLayer=l;
  if(a.art)artNames.push(a.name);
  for(j=0;j<a.groups.length;j++){
   b=a.groups[j];var g=l.groupItems.add();g.name=b.name;
   for(k=0;k<b.items.length;k++){c=b.items[k];where=i+'/'+j+'/'+k+' '+c.t;build(g,c);}
  }
 }
 where='save';var opt=new IllustratorSaveOptions();opt.pdfCompatible=true;opt.compressed=true;
 d.saveAs(new File(P.base+'.ai'),opt);d.close(SaveOptions.DONOTSAVECHANGES);d=null;
 where='reopen';d=app.open(new File(P.base+'.ai'));
 log.push(['DOC',d.layers.length,d.groupItems.length,d.pathItems.length,d.textFrames.length,d.rasterItems.length,d.placedItems.length,d.width,d.height].join('\t'));
 if(d.rasterItems.length||d.placedItems.length)throw Error('non-native item');
 for(i=0;i<d.layers.length;i++){
  a=d.layers[i];if(!a.visible)throw Error('hidden layer');
  for(j=0;j<a.groupItems.length;j++){
   b=a.groupItems[j];
   log.push(['GROUP',a.name,b.name,b.pathItems.length,b.textFrames.length,b.rasterItems.length].join('\t'));
   for(k=0;k<b.pageItems.length;k++){
    c=b.pageItems[k];if(c.hidden||(c.typename!='PathItem'&&c.typename!='TextFrame'))throw Error('unexpected object '+c.typename);
    var box=c.visibleBounds;
    log.push(['BOX',b.name,c.typename,box[0],H-box[1],box[2],H-box[3]].join('\t'));
   }
  }
 }
 for(i=0;i<d.textFrames.length;i++){
  a=d.textFrames[i];log.push(['TEXT',a.parent.name,a.contents,a.anchor[0],H-a.anchor[1],a.width,a.textRange.characterAttributes.textFont.name].join('\t'));
 }
 where='export';png('full');png('native');png('art');
 where='edit';var t=d.textFrames[0],prev=t.contents;t.contents='UI_TEST';if(t.contents!='UI_TEST')throw Error('edit');t.contents=prev;
 var q=d.pathItems[0],left=q.left;q.translate(5,0);if(Math.abs(q.left-left-5)>0.1)throw Error('translate');q.translate(-5,0);
 log.push('EDIT_OK '+q.parent.name+' '+t.parent.name);
 var report=new File(P.base+'.tsv');report.encoding='UTF-8';if(!report.open('w'))throw Error('report');
 report.write(log.join('\n'));report.close();return log[0];
}catch(e){return 'ERROR '+where+' line '+e.line+' '+e;}
finally{try{if(d)d.close(SaveOptions.DONOTSAVECHANGES);}finally{app.userInteractionLevel=old;}}
})
