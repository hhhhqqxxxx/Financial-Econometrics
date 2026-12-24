s=readRDS(path("sample","pairs.rds"))
p=s[,.(id,pos,firm)]
for(nm in fields){
 z=as.matrix(s[,paste0(nm,1:3),with=FALSE])
 v=ifelse(z[,1]==z[,2]|z[,1]==z[,3],z[,1],ifelse(z[,2]==z[,3],z[,2],rowSums(z)-pmin(z[,1],z[,2],z[,3])-pmax(z[,1],z[,2],z[,3])))
 stopifnot(all(v==apply(z,1,median)))
 cat(nm,"all distinct",sum(z[,1]!=z[,2]&z[,2]!=z[,3]&z[,1]!=z[,3]),"\n")
 set(p,j=nm,value=as.integer(v))
}
hit=function(regex)as.integer(grepl(regex,s$text,perl=TRUE))
clean=function(x)gsub("(*UCP)尊敬的|您好|你好|请问|贵公司|公司|董秘|谢谢|感谢|投资者|[\\s，。？！、,!?：:]+","",x,perl=TRUE)
stopifnot(clean("尊敬的　投资者，请问贵公司123.谢谢!")== "123.",nchar("\U0001F680")==1)
p[,closed:=hit("是否|有无|能否|有没有|是不是|会不会|吗|可否|能不能")]
p[,anchor:=hit("[0-9]")]
p[,priority:=hit("重要|关键|重点|核心|重大|紧急|迫切|关心|关注|务必")]
p[,length:=log(1+nchar(clean(s$text)))]
p[, broad:=as.integer(score>=3)]
p[, strict:=as.integer(score==4)]
stopifnot(!anyNA(p),all(p$strict<=p$broad),all(p$pos==rep(1:2,nrow(p)/2)))
print(p[,.N,by=score])
emit(p,"panel")
saveRDS(p,dest("panel.rds"))
