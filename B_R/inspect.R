library(data.table)
library(fixest)
for(f in list.files("input",pattern="csv$",full.names=TRUE)){
 x=read.csv(f,colClasses="character",na.strings=NULL,check.names=FALSE, fileEncoding="UTF-8-BOM")
 y=fread(f,colClasses="character",na.strings=NULL,strip.white=FALSE,encoding="UTF-8")
 print(dim(x));print(colSums(x!=as.data.frame(y)));print(table(nchar(x[[1]])));print(head(x[[1]],2))
 if(ncol(x)==9) z=x else {print(table(x$pos));i=match(x[[1]],z[[1]]);print(sum(is.na(i)));print(sum(x[[3]]!=z[[2]][i]));print(sum(x[[5]]!=z$a[i]))}
}
print(packageVersion("fixest"));print(args(degrees_freedom))
