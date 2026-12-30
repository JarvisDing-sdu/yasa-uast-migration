// Separate from the exporter, and traversing the original source, not the .i.
#include "clang/AST/ASTConsumer.h"
#include "clang/AST/ASTContext.h"
#include "clang/AST/Expr.h"
#include "clang/AST/Stmt.h"
#include "clang/Basic/SourceManager.h"
#include "clang/Frontend/CompilerInstance.h"
#include "clang/Frontend/FrontendPluginRegistry.h"
#include "llvm/Support/raw_ostream.h"
using namespace clang;
namespace {
struct Locals : ASTConsumer {
  SourceManager *sm = nullptr;
  void visit(const Stmt *s) {
    if(!s)return;
    if (auto choice=dyn_cast<ChooseExpr>(s)) {
      if(!choice->isConditionDependent())visit(choice->getChosenSubExpr());
      return;
    }
    if(auto generic=dyn_cast<GenericSelectionExpr>(s)) {
      if(!generic->isResultDependent())visit(generic->getResultExpr());
      return;
    }
    if(auto trait=dyn_cast<UnaryExprOrTypeTraitExpr>(s)) {
      if(trait->getKind()!=UETT_SizeOf || !trait->getTypeOfArgument()->isVariableArrayType())return;
    }
#ifdef WITH_LAYOUTS
    if(const auto *list=dyn_cast<InitListExpr>(s)) {
      if(const auto *record=list->getType()->getAsRecordDecl()) {
        const auto loc=sm->getExpansionLoc(list->getBeginLoc());
        const auto *def=record->getDefinition();
        if(!def || !sm->isWrittenInMainFile(loc)) llvm::outs()<<"external\t0\t\n";
        else {
          llvm::outs()<<"init\t"<<sm->getExpansionLineNumber(loc)<<'\t'
                      <<sm->getFilename(sm->getExpansionLoc(def->getLocation()))<<'|';
          unsigned index=0,emitted=0;
          for(const auto *field:def->fields()) {
            if(field->isUnnamedBitField())continue;
            if(emitted==list->getNumInits())break;
            if(!def->isUnion()||field==list->getInitializedFieldInUnion()) {
              if(emitted++)llvm::outs()<<',';
              if(field->isAnonymousStructOrUnion())llvm::outs()<<"<anonymous-field:"<<index<<'>';
              else llvm::outs()<<field->getName();
            }
            ++index;
          }
          llvm::outs()<<'|'<<list->getNumInits()<<'\n';
        }
      }
    }
#elif defined(WITH_FIELDS)
    if(const auto *use=dyn_cast<MemberExpr>(s)) {
      const auto *field=dyn_cast<FieldDecl>(use->getMemberDecl());
      if(field) {
        const auto loc=sm->getExpansionLoc(use->getMemberLoc());
        const auto ref=sm->getExpansionLoc(field->getLocation());
        const auto start=sm->getExpansionLoc(field->getBeginLoc());
        if(!sm->isWrittenInMainFile(loc)) llvm::outs()<<"external\t0\t\n";
        else llvm::outs()<<(use->isArrow()?"->":".")<<'\t'
             <<sm->getExpansionLineNumber(loc)<<'\t'<<field->getName()<<'|'
             <<sm->getFilename(ref)<<'|'<<sm->getExpansionLineNumber(ref)<<'|'
             <<sm->getExpansionLineNumber(start)<<'\n';
      }
    }
#else
    if(auto use=dyn_cast<DeclRefExpr>(s)) {
      const auto *decl=dyn_cast<VarDecl>(use->getDecl());
      if(!decl||!decl->isLocalVarDeclOrParm()||!decl->getIdentifier())return;
      const auto loc=sm->getExpansionLoc(decl->getLocation());
      const auto ref=sm->getExpansionLoc(use->getLocation());
      if(!sm->isWrittenInMainFile(loc)||!sm->isWrittenInMainFile(ref)){
        llvm::outs()<<"external\t0\t\n";
        return;
      }
      llvm::outs()<<(isa<ParmVarDecl>(decl)?"parameter":"local")<<'\t'
                  <<sm->getExpansionLineNumber(ref)<<'\t'<<decl->getName()<<'/'
                  <<sm->getExpansionLineNumber(loc)<<'\n';
    }
#endif
    for(const auto *child:s->children())visit(child);
  }
  void HandleTranslationUnit(ASTContext &ast) override {
    sm=&ast.getSourceManager();
    llvm::outs()<<"EVENTS1\n";
    for(const auto *d:ast.getTranslationUnitDecl()->decls()) {
      const auto *fn=dyn_cast<FunctionDecl>(d);
      if(!fn || !fn->doesThisDeclarationHaveABody() || fn->isImplicit())continue;
      const auto loc=sm->getExpansionLoc(fn->getLocation());
      if(!sm->isWrittenInMainFile(loc))continue;
      llvm::outs()<<"function\t"<<sm->getExpansionLineNumber(loc)<<'\t'<<fn->getName()<<'\n';
      visit(fn->getBody());
    }
  }
};
class ReadReferences : public PluginASTAction {
  std::unique_ptr<ASTConsumer> CreateASTConsumer(CompilerInstance &,llvm::StringRef) override {
    return std::make_unique<Locals>();
  }
  bool ParseArgs(const CompilerInstance &,const std::vector<std::string>& args) override {
    return args.empty();
  }
};
}
static FrontendPluginRegistry::Add<ReadReferences> link("source-events","record local variable references");
