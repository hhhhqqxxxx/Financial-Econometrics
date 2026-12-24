Sys.setenv(LANG="en_US.UTF-8",LC_ALL="English_United States.utf8")
source("common.R",encoding="UTF-8")
a=commandArgs(TRUE)
if(length(a)){
 stopifnot(length(a)==2,a[1]%in%stages,grepl("^[a-zA-Z0-9_-]+$",a[2]))
 id=a[2]; todo=match(a[1],stages)
}else{
 id=paste0(format(Sys.time(),"%Y%m%d_%H%M%S"),"_",Sys.getpid());todo=seq_along(stages)
}
root=file.path("runs",id)
if(!dir.exists(root))dir.create(root,recursive=TRUE)
logfile=file.path(root,"controller.log")
note=function(...){
 line=paste(Sys.time(),Sys.getpid(),...)
 cat(line,"\n");cat(line,"\n",file=logfile,append=TRUE)
}
code=c("run.R","run.ps1","common.R","worker.R",paste0(stages,".R"))
runstage=function(i){
 name=stages[i];d=file.path(root,name)
 if(dir.exists(d))stop("Existing stage preserved, use a new run id")
 dir.create(d)
 state=function(status){
  writeLines(c(name,status,as.character(Sys.time()),as.character(Sys.getpid())),file.path(d,"state.txt"))
  manifest(file.path(d,"state.txt"),file.path(d,"state.sha256"))
  note(name,status)
 }
 state("RUNNING")
 tryCatch({
  inputs=c(frozen(),code)
  for(j in seq_len(i-1)){
   p=file.path(root,stages[j])
   verify(file.path(p,"state.sha256"))
   stopifnot(readLines(file.path(p,"state.txt"))[2]=="PASS")
   for(k in c("inputs","outputs")) {
    m=file.path(p,paste0(k,".sha256"))
    inputs=c(inputs,m,verify(m))
   }
   inputs=c(inputs,file.path(p,c("state.txt","state.sha256")))
  }
  manifest(unique(inputs),file.path(d,"inputs.sha256"))
  rc=system2(file.path(R.home("bin"),"Rscript.exe"),c("--vanilla","worker.R",name,id),
    stdout=file.path(d,"run.log"),stderr=file.path(d,"errors.log"))
  if(rc!=0)stop("worker exit ",rc," see ",d,"/errors.log")
  verify(file.path(d,"inputs.sha256"))
  files=list.files(d,full.names=TRUE)
  manifest(setdiff(files,file.path(d,c("state.txt","state.sha256","inputs.sha256"))),file.path(d,"outputs.sha256"))
  verify(file.path(d,"outputs.sha256"))
  state("PASS")
 },error=function(e){state("FAILED");stop(e)})
}
tryCatch({
 note("START",root)
 for(i in todo)runstage(i)
 if(last(todo)==5){
  paths=file.path(root,stages[c(2,2,3,4,4,4,4,4)],paste0(tables,".csv"))
  manifest(paths,file.path(root,"results.sha256"))
  if(!dir.exists("out"))dir.create("out")
  for(f in paths){
   target=file.path("out",basename(f))
   if(!file.exists(target))stopifnot(file.copy(f,target))
   stopifnot(sha(f)==sha(target))
  }
  note("8 CSV hashes match out")
 }
 note("COMPLETE")
},error=function(e){note("ERROR",conditionMessage(e));quit(status=1)})
