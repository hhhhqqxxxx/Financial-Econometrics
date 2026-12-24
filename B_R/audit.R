print(frozen())
loadcsv=function(f){
 p=file.path("input",f)
 y=fread(p,colClasses="character",na.strings=NULL,strip.white=FALSE,encoding="UTF-8")
 x=as.data.table(read.csv(p,colClasses="character",na.strings=NULL,check.names=FALSE,fileEncoding="UTF-8-BOM"))
 stopifnot(identical(names(y),names(x)),identical(dim(x),dim(y)),!anyNA(y),!anyNA(x))
 for(j in seq_along(y)){
  v=y[[j]]
  decoded=gsub('""','"',v,fixed=TRUE)
  stopifnot(all(validUTF8(v)),all(gsub("\r\n?","\n",decoded)==x[[j]]))
  cat(f,names(y)[j],"escaped",sum(decoded!=v),"CR",sum(grepl("\r",v)),"blank",sum(trim(decoded)==""),"\n")
  set(y,j=j,value=decoded)
 }
 y
}
raw=loadcsv("irm_full_raw.csv")
s=loadcsv("三模型汇总.csv")
stopifnot(identical(names(raw),strsplit("esId stockCode secid companyShortName pubDate author q a qaStatus"," ")[[1]]),
 identical(names(s),c("留言ID","pos","股票代码","诉求原文","管理层回复",
 unlist(lapply(labels,function(m)paste0("模型",m,"_",c("score","F_前瞻","Q_量化要求","E_解释要求","S_敏感事项")))))),
 nrow(raw)==29471,nrow(s)==4000,!anyDuplicated(raw$esId),all(nzchar(trim(raw$q))),
 all(grepl("^([0-9]+_)?[0-9]+$",raw$esId)),all(grepl("^[0-9]{6}$",raw$stockCode)),
 all(vapply(s,function(x)all(nzchar(trim(x))),TRUE)))
print(raw[,.(n=.N,missing_secid=sum(secid=="")),by=.(prefix=grepl("_",esId))])
print(raw[,.(firms=uniqueN(stockCode),names=uniqueN(companyShortName),leading_zero=sum(startsWith(stockCode,"0")))])
print(raw[, .N,by=.(qaStatus,blank=trim(a)=="")])
setnames(s,c("id","pos","firm","text","answer",unlist(lapply(1:3,function(j)paste0(fields,j)))))
for(j in 6:20){
 v=s[[j]]
 stopifnot(all(v %in% as.character(if(startsWith(names(s)[j],"score"))0:4 else 0:1)))
 set(s,j=j,value=as.integer(v))
}
i=match(s$id,raw$esId)
stopifnot(!anyNA(i),all(s$firm==raw$stockCode[i]),all(s$answer==raw$a[i]),
 all(s$pos%in%c("1","2")),!anyDuplicated(s,by=c("id","pos")),all(s[,.N,by=id]$N==2))
s[,pos:=as.integer(pos)]
saveRDS(list(raw=raw,s=s),dest("audit.rds"),compress=FALSE)
