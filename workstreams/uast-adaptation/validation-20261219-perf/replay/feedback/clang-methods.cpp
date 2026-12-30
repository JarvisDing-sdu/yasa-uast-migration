// Independent source-of-truth for a limited set of C++ syntax events.
#include "clang/AST/ASTConsumer.h"
#include "clang/AST/ASTContext.h"
#include "clang/AST/DeclCXX.h"
#include "clang/AST/ExprCXX.h"
#include "clang/AST/StmtCXX.h"
#include "clang/AST/Mangle.h"
#include "clang/Basic/SourceManager.h"
#include "clang/Frontend/CompilerInstance.h"
#include "clang/Frontend/FrontendPluginRegistry.h"
#include "llvm/Support/raw_ostream.h"
#ifdef METHODS_SYMBOLS
#include "llvm/Support/JSON.h"
#endif
using namespace clang;
namespace {
class Methods final : public ASTConsumer {
  const SourceManager *sm = nullptr;
#ifdef METHODS_SYMBOLS
  ASTNameGenerator *links = nullptr;
  std::string operand(const Expr *e) const {
    if (!e) return "";
    const auto *x = e->IgnoreParenImpCasts();
    if (const auto *r = dyn_cast<DeclRefExpr>(x)) {
      if (isa<VarDecl, BindingDecl>(r->getDecl())) return "id:"+r->getDecl()->getNameAsString();
    }
    if (isa<CXXThisExpr>(x)) return "this";
    if (const auto *m = dyn_cast<MemberExpr>(x)) {
      auto base = operand(m->getBase());
      if (!base.empty() && !m->getMemberDecl()->getNameAsString().empty())
        return base+"."+m->getMemberDecl()->getNameAsString();
    }
    if (const auto *n = dyn_cast<IntegerLiteral>(x); n && n->getValue().getActiveBits()<32)
      return "int:"+std::to_string(n->getValue().getZExtValue());
    if (const auto *b = dyn_cast<CXXBoolLiteralExpr>(x)) return b->getValue()?"true":"false";
    if (const auto *c = dyn_cast<CallExpr>(x); c && c->getDirectCallee())
      return "call:"+c->getDirectCallee()->getNameAsString();
    return "";
  }
  void describe(const CallExpr *call, const FunctionDecl *fn, llvm::StringRef name) const {
    std::string symbol;
    if (fn && !fn->isDependentContext() && !fn->getDeclName().isEmpty())
      symbol=links->getName(fn);
    llvm::json::Array args;
    for(auto *arg:call->arguments())args.push_back(operand(arg));
    // Keep the reference data tab separated and quote arbitrary symbol spellings.
    llvm::json::Array row{name, symbol, std::move(args)};
#ifdef METHODS_EXPRESSION_RANGE
    // Stmt dispatches to the actual operator subclass. CallExpr alone
    // reports the operator token, which need not be on the first line.
    unsigned at=line(static_cast<const Stmt*>(call)->getBeginLoc());
    row.push_back(line(call->getBeginLoc()));
    PresumedLoc declaration = fn ? sm->getPresumedLoc(sm->getExpansionLoc(fn->getLocation())) : PresumedLoc();
    row.push_back(declaration.isValid()?declaration.getFilename():"");
    row.push_back(declaration.isValid()?declaration.getLine():0);
#else
    unsigned at=line(call->getBeginLoc());
#endif
    llvm::outs()<<call->getStmtClassName()<<'\t'<<at<<'\t'<<llvm::json::Value(std::move(row))<<'\n';
  }
#endif
  unsigned line(SourceLocation loc) const {
#ifdef METHODS_DETAIL
    return sm->getPresumedLineNumber(sm->getExpansionLoc(loc));
#else
    return sm->getExpansionLineNumber(loc);
#endif
  }
  void event(const Stmt *s, llvm::StringRef name = "") const {
    llvm::outs()<<s->getStmtClassName()<<'\t'<<line(s->getBeginLoc())<<'\t'<<name<<'\n';
  }
  void inspect(const Stmt *s) const {
#ifdef METHODS_SELECTED
    if (!s) return;
    // C _Generic and GNU choose-expr contain alternatives that cannot execute.
    // Traversing children() unconditionally duplicates some libc calls.
    if (const auto *generic=dyn_cast<GenericSelectionExpr>(s)) {
      if (!generic->isResultDependent()) inspect(generic->getResultExpr());
      return;
    }
    if (const auto *choice=dyn_cast<ChooseExpr>(s)) {
      if (!choice->isConditionDependent()) inspect(choice->getChosenSubExpr());
      return;
    }
    if (const auto *trait=dyn_cast<UnaryExprOrTypeTraitExpr>(s)) {
      if (trait->getKind()==UETT_SizeOf && !trait->isArgumentType() &&
          trait->getArgumentExpr()->getType()->isVariableArrayType())
        inspect(trait->getArgumentExpr());
      return;
    }
#endif
#ifdef METHODS_DETAIL
    if(!s)return;
    if(const auto *d=dyn_cast<CXXDefaultArgExpr>(s))return inspect(d->getExpr());
    if(const auto *body=dyn_cast<CoroutineBodyStmt>(s))return inspect(body->getBody());
    if(const auto *ret=dyn_cast<CoreturnStmt>(s))return inspect(ret->getOperand());
    if(const auto *aw=dyn_cast<CoawaitExpr>(s))return inspect(aw->getOperand());
    if(const auto *y=dyn_cast<CoyieldExpr>(s)) {
      auto *operand=y->getOperand()->IgnoreImplicit();
      if(const auto *call=dyn_cast<CXXMemberCallExpr>(operand);
         call&&call->getMethodDecl()&&call->getMethodDecl()->getNameAsString()=="yield_value")
        return inspect(call->getArg(0));
      return inspect(operand);
    }
#endif
    if(!s || isa<UnaryExprOrTypeTraitExpr,CXXNoexceptExpr,
                  TypeTraitExpr,CXXDefaultArgExpr,CXXDefaultInitExpr>(s))return;
    if (const auto *id=dyn_cast<CXXTypeidExpr>(s);id && !id->isPotentiallyEvaluated())return;
    if (const auto *lambda=dyn_cast<LambdaExpr>(s)) {
      for(auto init:lambda->capture_inits())inspect(init);
      return;
    }
    if (isa<CallExpr>(s)){
      auto *call=cast<CallExpr>(s);
      const auto *fn=call->getDirectCallee();
#ifdef METHODS_CALLS
      std::string callee="@";
      if(fn)callee=fn->getNameAsString();
      else if(auto *ref=dyn_cast<DeclRefExpr>(call->getCallee()->IgnoreParenImpCasts()))
        callee=ref->getDecl()->getNameAsString();
      else if(auto *field=dyn_cast<MemberExpr>(call->getCallee()->IgnoreParenImpCasts()))
        callee=field->getMemberDecl()->getNameAsString();
#ifdef METHODS_SYMBOLS
      describe(call,fn,callee);
#else
      event(s,callee+"/"+std::to_string(call->getNumArgs()));
#endif
#else
      event(s,fn?fn->getNameAsString():"@");
#endif
    } else if(isa<IfStmt,WhileStmt,ForStmt,DoStmt,ReturnStmt,SwitchStmt,CaseStmt,
                  DefaultStmt,BreakStmt,ContinueStmt,GotoStmt,LabelStmt,
                  CXXForRangeStmt,ConditionalOperator>(s)) {
      event(s);
    }
    if(auto *loop=dyn_cast<CXXForRangeStmt>(s)) {
#ifdef METHODS_DETAIL
      // The concrete decomposition lowering retains the iterator protocol.
      if(isa_and_nonnull<DecompositionDecl>(loop->getLoopVariable()) &&
         loop->getBeginStmt() && loop->getEndStmt() &&
         !loop->getRangeInit()->getType()->isArrayType()) {
        for(auto *part:loop->children())inspect(part);
        return;
      }
#endif
      inspect(loop->getInit());
      inspect(loop->getRangeInit());
      inspect(loop->getBody());
      return;
    }
    for(auto *child:s->children())inspect(child);
#ifdef METHODS_BINDINGS
    if(const auto *d=dyn_cast<DeclStmt>(s))
      for(const auto *decl:d->decls())
        if(const auto *split=dyn_cast<DecompositionDecl>(decl))
          for(const auto *binding:split->bindings())
            if(const auto *holder=binding->getHoldingVar()) inspect(holder->getInit());
#endif
  }
  void walk(const DeclContext *body, ASTNameGenerator &names) const {
    for(auto *decl:body->decls()){
      if(decl->isImplicit())continue;
      if(auto *ns=dyn_cast<NamespaceDecl>(decl)){walk(ns,names);continue;}
      if(auto *link=dyn_cast<LinkageSpecDecl>(decl)){walk(link,names);continue;}
      if(auto *record=dyn_cast<CXXRecordDecl>(decl)){
        if(record->isCompleteDefinition() && !record->isDependentContext()
           && !isa<ClassTemplateSpecializationDecl>(record) && !record->isLambda() &&
           sm->isWrittenInMainFile(sm->getExpansionLoc(record->getLocation())))walk(record,names);
        continue;
      }
      const auto *fn=dyn_cast<FunctionDecl>(decl);
      if(!fn || isa<CXXConstructorDecl,CXXDestructorDecl>(fn) || fn->isDefaulted() ||
         fn->isDependentContext() || fn->getTemplatedKind()!=FunctionDecl::TK_NonTemplate ||
         !fn->doesThisDeclarationHaveABody() || !sm->isWrittenInMainFile(sm->getExpansionLoc(fn->getLocation())))continue;
      auto *block=fn->getBody();
      if(!block)continue;
      llvm::outs()<<"function\t"<<line(fn->getLocation())<<'\t'<<names.getName(fn)<<'\t'<<fn->getNameAsString()<<'\n';
      inspect(block);
    }
  }
public:
  void HandleTranslationUnit(ASTContext &ctx) override{
    sm=&ctx.getSourceManager();
    ASTNameGenerator names(ctx);
#ifdef METHODS_SYMBOLS
    links=&names;
#endif
    llvm::outs()<<"METHODS1\n";
    walk(ctx.getTranslationUnitDecl(),names);
  }
};
class Action : public PluginASTAction {
  std::unique_ptr<ASTConsumer> CreateASTConsumer(CompilerInstance &,llvm::StringRef) override{
    return std::make_unique<Methods>();
  }
  bool ParseArgs(const CompilerInstance &,const std::vector<std::string>&args) override{return args.empty();}
};
}
static FrontendPluginRegistry::Add<Action> link("source-methods","record primary-source method bodies");
