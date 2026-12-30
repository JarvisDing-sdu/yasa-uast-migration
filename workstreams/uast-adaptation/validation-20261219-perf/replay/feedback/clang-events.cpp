// Read the compiler's input AST directly, independently of the YASA conversion.
// Emits one line per function or event. No statement text or project knowledge.
#include "clang/AST/ASTConsumer.h"
#include "clang/AST/ASTContext.h"
#include "clang/AST/DeclCXX.h"
#include "clang/AST/Expr.h"
#include "clang/AST/Stmt.h"
#include "clang/Basic/SourceManager.h"
#include "clang/Frontend/CompilerInstance.h"
#include "clang/Frontend/FrontendPluginRegistry.h"
#include "llvm/Support/raw_ostream.h"
using namespace clang;
namespace {
struct Events : ASTConsumer {
  const SourceManager *sm = nullptr;
  void event(const Stmt *s, llvm::StringRef kind, llvm::StringRef arg = "") const {
    auto loc=sm->getExpansionLoc(s->getBeginLoc());
    llvm::outs() << kind << '\t' << sm->getExpansionLineNumber(loc) << '\t' << arg << '\n';
  }
  static std::string target(const Expr *callee) {
    auto e=callee->IgnoreParenImpCasts();
    if(auto ref=dyn_cast<DeclRefExpr>(e))return ref->getDecl()->getNameAsString();
    if(auto field=dyn_cast<MemberExpr>(e))return field->getMemberDecl()->getNameAsString();
    return "@";
  }
  void visit(const Stmt *s) {
    if(!s)return;
    if(auto choice=dyn_cast<ChooseExpr>(s)) {
      if(!choice->isConditionDependent())visit(choice->getChosenSubExpr());
      return;
    }
    if(auto generic=dyn_cast<GenericSelectionExpr>(s)) {
      if(!generic->isResultDependent())visit(generic->getResultExpr());
      return;
    }
    if(auto trait=dyn_cast<UnaryExprOrTypeTraitExpr>(s)) {
      if(trait->getKind()==UETT_SizeOf && !trait->isArgumentType()
         && trait->getArgumentExpr()->getType()->isVariableArrayType())visit(trait->getArgumentExpr());
      return;
    }
#ifdef WITH_ATOMICS
    if(auto atomic=dyn_cast<AtomicExpr>(s)) {
      event(s,"AtomicExpr",atomic->getOpAsString().str()+"/"+std::to_string(atomic->getNumSubExprs()));
    }
#endif
    if(auto call=dyn_cast<CallExpr>(s)) {
      event(s,"CallExpr",target(call->getCallee())+"/"+std::to_string(call->getNumArgs()));
    } else if(auto op=dyn_cast<BinaryOperator>(s);op&&op->isAssignmentOp()) {
      event(s,"assign",op->getOpcodeStr());
    } else if(auto op=dyn_cast<UnaryOperator>(s);op&&op->isIncrementDecrementOp()) {
      event(s,"change",UnaryOperator::getOpcodeStr(op->getOpcode()));
    } else if(auto go=dyn_cast<GotoStmt>(s)) {
      event(s,"GotoStmt",go->getLabel()->getName());
    } else if(auto label=dyn_cast<LabelStmt>(s)){
      event(s,"LabelStmt",label->getName());
    } else if(isa<ReturnStmt,IfStmt,WhileStmt,ForStmt,DoStmt,BreakStmt,ContinueStmt,
                   SwitchStmt,CaseStmt,DefaultStmt,ConditionalOperator>(s)) {
      event(s,s->getStmtClassName());
    }
    for(auto c:s->children())visit(c);
  }
  void HandleTranslationUnit(ASTContext &c) override {
    sm=&c.getSourceManager();
    llvm::outs()<<"EVENTS1\n";
    for(auto d:c.getTranslationUnitDecl()->decls()) {
      auto fn=dyn_cast<FunctionDecl>(d);
      if(!fn || !fn->doesThisDeclarationHaveABody() || fn->isImplicit())continue;
      auto loc=sm->getExpansionLoc(fn->getLocation());
      if(!sm->isWrittenInMainFile(loc))continue;
      llvm::outs()<<"function\t"<<sm->getExpansionLineNumber(loc)<<'\t'<<fn->getName()<<'\n';
      visit(fn->getBody());
    }
  }
};
class Action : public PluginASTAction {
  std::unique_ptr<ASTConsumer> CreateASTConsumer(CompilerInstance &,llvm::StringRef) override{
    return std::make_unique<Events>();
  }
  bool ParseArgs(const CompilerInstance &,const std::vector<std::string>&args) override {
    return args.empty();
  }
};
}
static FrontendPluginRegistry::Add<Action> link("source-events","record primary-source expressions and control statements");
