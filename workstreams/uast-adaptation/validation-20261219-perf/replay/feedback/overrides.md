# 继承关系和同名方法的区分

在已有的 glslang 构建目标检查以下预期。TIntermNode::getAsTyped 返回 glslang::TIntermTyped*。子类位于 glslang 命名空间内，同一类型写作 TIntermTyped*。常量和非常量两个成员各自有对应的重写。检查 TIntermTyped → TIntermNode、TIntermOperator → TIntermTyped、TIntermBinary → TIntermOperator 和相应基类构造调用。只看基类名不足以证明方法绑定，不允许把编译期的重写关系当作运行时唯一目标。

独立正例包含跨命名空间、类型别名、协变返回、继承两层、参数和接收对象。负例包含同名别名代表不同类型、派生类引入同名的新虚方法、非虚隐藏、接收对象不确定以及损坏的编译器元数据。原有虚分派诊断不得仅为减少计数而删除。以 mapkeys 为对照，在主文件普通函数上再次检查调用点、可比较的直接目标和实参。
