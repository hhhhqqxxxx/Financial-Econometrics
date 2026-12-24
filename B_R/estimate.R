s=readRDS(path("sample","pairs.rds"))
p=readRDS(path("variables","panel.rds"))
i=which(p$pos==1); j=i+1L
stopifnot(identical(p$id[i],p$id[j]),identical(p$firm[i],p$firm[j]),identical(p$id,s$id))
desc=paired=main=shared=own=checks=list()
fits=list()
correction=ssc(K.adj=TRUE,K.fixef="none",K.exact=FALSE,G.adj=TRUE,G.df="min",t.df="min")
for(y in c("broad","strict")){
 v=p[[y]]
 desc[[y]]=p[,.(n=.N,mean=mean(get(y)),sd=sd(get(y)),min=min(get(y)),max=max(get(y))),by=pos][,outcome:=y]
 a=mean(v[i]); b=mean(v[j]); D=mean(v[i]!=v[j]);ref=a*(1-b)+(1-a)*b
 paired[[y]]=data.table(outcome=y,n=length(i),p1=a,p2=b,gap=a-b,D=D,reference=ref,D_minus_reference=D-ref)
 for(h in 1:8){
  m=if(h<=2)c("base","extended")[h] else labels[(h-3)%%3+1]
  group=if(h<=2)"models" else if(h<=5)"by_model" else "by_model_own"
  key=paste(group,m,y,sep="/")
  vars=if(h==2)c(baseX,extra) else baseX
  X=if(h<=5)p[,..vars] else setnames(copy(s[,paste0(vars,h-5),with=FALSE]),vars)
  score=if(h<=2)p$score else s[[paste0("score",(h-3)%%3+1)]]
  Y=as.integer(if(y=="broad")score>=3 else score==4)
  d=as.data.table(as.matrix(X[i])-as.matrix(X[j]))
  d[,dy:=Y[i]-Y[j]];d[,firm:=p$firm[i]]
  n=nrow(d);G=uniqueN(d$firm)
  f=feols(reformulate(vars,"dy"),data=d,vcov=~firm,ssc=correction,nthreads=1)
  default=summary(f,vcov=~firm,ssc=ssc())
  df=degrees_freedom(f,"t")
  stopifnot(nobs(f)==n,length(coef(f))==length(vars)+1,df==G-1)
  stats=function(obj){
   t=coeftable(obj);ci=confint(obj,level=.95)
   data.table(model=m,outcome=y,gap=t[1,1],se=t[1,2],lo=ci[1,1],hi=ci[1,2],p=t[1,4],adjR2=as.numeric(r2(obj,"ar2")))
  }
  r=stats(f);u=stats(default)
  checks[[key]]=data.table(key_id=key,df=df,default_df=degrees_freedom(default,"t"),
   se=r$se,default_se=u$se,delta_se=u$se-r$se,default_lo=u$lo,delta_lo=u$lo-r$lo,
   default_hi=u$hi,delta_hi=u$hi-r$hi,default_p=u$p,delta_p=u$p-r$p)
  if(h<=2) main[[key]]=r[,.(outcome,model,n,G,first=a,second=b,gap,se,lo,hi,p,adjR2)]
  else if(h<=5) shared[[key]]=r else own[[key]]=r
  fits[[key]]=list(beta=coef(f),V=vcov(f),df=df)
  print(key);print(coeftable(f))
 }
}
emit(rbindlist(desc)[,.(outcome,pos,n,mean,sd,min,max)],"descriptive")
emit(rbindlist(paired),"paired")
emit(rbindlist(main),"models");emit(rbindlist(shared),"by_model");emit(rbindlist(own),"by_model_own")
emit(rbindlist(checks),"defaults")
saveRDS(fits,dest("fits.rds"))
