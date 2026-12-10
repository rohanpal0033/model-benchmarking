# Ball-Tracking/models/builder.py

class Registry: 
    def __init__(self, name):
        self._name = name          
        self._module_dict = dict() 

    def register_module(self, cls):
        self._module_dict[cls.__name__] = cls 
        return cls

    def get(self, module_name):
        ret = self._module_dict.get(module_name)
        if ret is None:
            raise KeyError(f"{module_name} is not registered in {self._name}")
        return ret

BACKBONES = Registry('backbone')
NECKS = Registry('neck')
HEADS = Registry('head')
MODELS = Registry('models')

def build(cfg, registry):
    args = cfg.copy()
    module_name = args.pop('type')
    module_cls = registry.get(module_name)
    return module_cls(**args)

# 创建专用的构建函数

def build_backbone(cfg):
    return build(cfg, BACKBONES)

def build_neck(cfg):
    return build(cfg, NECKS)

def build_head(cfg):
    return build(cfg, HEADS)

def build_model(cfg):
    return build(cfg, MODELS)

def build_PIhead(cfg):
    return build(cfg, HEADS)