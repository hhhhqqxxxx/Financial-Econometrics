options(warn=2, digits=17)
library(data.table)
library(fixest)
setDTthreads(1)
setFixest_nthreads(1)
sha=function(f) digest::digest(readBin(f,"raw",n=file.size(f)),algo="sha256",serialize=FALSE)
manifest=function(fs,dest){
 stopifnot(length(fs)>0,all(file.exists(fs)))
 writeLines(paste(vapply(fs,sha,""),fs,sep="  "),dest,useBytes=TRUE)
}
verify=function(path,root=""){
 lines=readLines(path,encoding="UTF-8")
 files=substring(lines,67)
 stopifnot(length(lines)>0,!anyDuplicated(files),all(grepl("^[a-f0-9]{64}  ",lines)))
 for(i in seq_along(files)){
  f=paste0(root,files[i])
  if(!file.exists(f)||sha(f)!=substr(lines[i],1,64))stop("SHA256 mismatch ",f)
 }
 files
}
frozen=function(){
 files=verify("input/SHA256.txt","input/")
 stopifnot(setequal(files,c("irm_full_raw.csv","三模型汇总.csv","口径补充.md","R端复现任务书.md")))
 c("input/SHA256.txt",paste0("input/",files))
}
csv=function(x,file){
 stopifnot(!anyNA(x),all(vapply(x,function(v)!is.numeric(v)||all(is.finite(v)),TRUE)))
 z=lapply(x,function(v)if(is.double(v))sprintf("%.17g",v) else as.character(v))
 fwrite(as.data.table(z),file,quote="auto",eol="\n",encoding="UTF-8")
}
stages=c("audit","sample","variables","estimate","validate")
tables=c("flow","identification","panel","descriptive","paired","models","by_model","by_model_own")
labels=c("A_GPT6.3","B_豆包","C_DeepSeekV4")
baseX=c("F","Q","E","S")
extra=c("closed","anchor","priority","length")
fields=c("score",baseX)
trim=function(x)trimws(x,whitespace="[\\h\\v]")
