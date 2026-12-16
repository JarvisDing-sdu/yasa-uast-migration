#ifndef VF_BINDING
#error Choose a numeric binding before including the policy
#endif
#if VF_BINDING
#define VF_PICK(a, b) (a)
#else
#define VF_PICK(a, b) (b)
#endif
