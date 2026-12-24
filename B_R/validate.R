tol=1e-10
check=function(x,y){
 stopifnot(length(x)==length(y),all(is.finite(x)),all(abs(x-y)<tol))
}
schemas=c("stage n","id kind","id pos firm score F Q E S closed anchor priority length broad strict",
 "outcome pos n mean sd min max","outcome n p1 p2 gap D reference D_minus_reference",
 "outcome model n G first second gap se lo hi p adjR2",rep("model outcome gap se lo hi p adjR2",2))
inputs=list()
for(k in seq_along(tables)){
 tab=tables[k]
 z=fread(path(stages[c(2,2,3,4,4,4,4,4)[k]],paste0(tab,".csv")),encoding="UTF-8",
         colClasses=if(tab=="panel")c(id="character",firm="character") else NULL)
 stopifnot(identical(names(z),strsplit(schemas[k]," ")[[1]]),!anyNA(z),!anyDuplicated(z))
 inputs[[tab]]=z
}
s=readRDS(path("sample","pairs.rds"))
rawdata=readRDS(path("audit","audit.rds"))
p=inputs$panel
ids=inputs$identification
stopifnot(identical(ids$id,rawdata$raw$esId),all(ids$kind%in%c("short","long","numbered","implicit","excluded")),
 identical(inputs$flow$stage,c("raw","replied","no_third","matched")),identical(p$id,s$id),
 identical(p$pos,s$pos),identical(p$firm,s$firm),all(ids$kind[match(p$id,ids$id)]!="excluded"))
check(inputs$flow$n[c(1,4)],c(nrow(ids),nrow(p)/2))
for(nm in fields){
 z=as.matrix(s[,paste0(nm,1:3),with=FALSE])
 check(p[[nm]],apply(z,1,function(a)sort(a)[2]))
}
check(p$broad,1*(p$score>=3));check(p$strict,1*(p$score==4))
for(nm in extra)check(p[[nm]],readRDS(path("variables","panel.rds"))[[nm]])
one=which(p$pos==1); two=match(p$id[one],p$id[p$pos==2])
two=which(p$pos==2)[two]
stopifnot(identical(p$id[one],p$id[two]),identical(p$firm[one],p$firm[two]))
firm=p$firm[one]
n=length(one);G=length(unique(firm));df=G-1;crit=qt(.975,df)
fits=readRDS(path("estimate","fits.rds"))
stopifnot(length(inputs)==8)
check(vapply(inputs,nrow,1L),c(4,nrow(ids),2*n,4,2,4,6,6))
report=list()
for(y in c("broad","strict")){
 v=p[[y]];a=mean(v[one]);b=mean(v[two]);D=sum(abs(v[one]-v[two]))/n;ref=a+b-2*a*b
 check(unlist(inputs$paired[outcome==y,-1]),c(n,a,b,a-b,D,ref,D-ref))
 for(l in 1:2){
  w=v[p$pos==l];mu=sum(w)/n
  check(unlist(inputs$descriptive[outcome==y&pos==l,-(1:2)]),
        c(n,mu,sqrt(sum((w-mu)^2)/(n-1)),min(w),max(w)))
 }
 for(g in tables[6:8])for(m in if(g=="models")c("base","extended") else labels){
  row=inputs[[g]][model==m&outcome==y]
  stopifnot(nrow(row)==1)
  key=paste(g,m,y,sep="/")
  fit=fits[[key]]
  h=match(m,labels)
  sc=if(is.na(h))p$score else s[[paste0("score",h)]]
  outcome=as.numeric(if(y=="strict")sc==4 else sc>=3)
  dy=outcome[one]-outcome[two]
  controls=if(m=="extended")c(baseX,extra) else baseX
  X=cbind(1,sapply(controls,function(col){
   val=if(g=="by_model_own")s[[paste0(col,h)]] else p[[col]]
   val[one]-val[two]
  }))
  k=ncol(X)
  beta=qr.solve(X,dy)
  e=drop(dy-X%*%beta)
  bread=solve(crossprod(X))
  scores=rowsum(X*e,firm)
  cr=G/(G-1)*(n-1)/(n-k)
  V=cr*bread%*%crossprod(scores)%*%bread
  se=sqrt(V[1,1]);b0=unname(beta[1])
  adj=1-(sum(e^2)/(n-k))/var(dy)
  prob=2*pt(-abs(b0/se),df)
  check(beta,fit$beta);check(V,fit$V);check(fit$df,df)
  check(unlist(row[,.(gap,se,lo,hi,p,adjR2)]),c(b0,se,b0-crit*se,b0+crit*se,prob,adj))
  check(c(row$hi-row$gap,row$gap-row$lo)/row$se,rep(crit,2))
  check(row$p/prob,1)
  if(g=="models")check(unlist(row[,.(n,G,first,second)]),c(n,G,a,b))
  report[[key]]=data.table(spec=key,n=n,k=k,G=G,df=df,CR1=cr,t975=crit,
   beta_max_error=max(abs(beta-fit$beta)),V_max_error=max(abs(V-fit$V)),
   se_error=abs(row$se-se),halfwidth_error=abs(row$hi-row$gap-crit*se),
   p_error=abs(row$p-prob),adj_error=abs(row$adjR2-adj))
 }
}
stopifnot(length(report)==16,setequal(names(report),names(fits)))
results=rbindlist(report)
print(results)
emit(results,"verification")
cat("PASS schemas, keys, votes, paired moments, QR, CR1, t, CI, p, adjusted R2\n")
