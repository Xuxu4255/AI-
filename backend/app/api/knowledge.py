"""兼容旧阅读地址，写入时校验知识所有权。"""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from app import security, models
from app.database import get_db
from app.services import spaces

router = APIRouter()


# 通过旧地址查询公有知识列表
@router.get('/knowledge')
def listing(category_id: int = None, keyword: str = None, status: str = None,
    db: Session = Depends(get_db), user=Depends(security.get_current_user)):
    query = spaces.scoped(db, user, 'public', category_id)
    if keyword: query = query.filter(models.Knowledge.keyword.contains(keyword, autoescape=True))
    if status: query = query.filter(models.Knowledge.status == status)
    items = query.order_by(models.Knowledge.kid.desc()).all()
    return {'count': len(items), 'items': [spaces.serialize(db, k, user) for k in items]}


# 通过旧地址读取知识详情
@router.get('/knowledge/{knowledge_kid}')
def detail(knowledge_kid: int, db: Session = Depends(get_db), user=Depends(security.get_current_user)):
    return spaces.serialize(db, spaces.get_item(db, user, knowledge_kid), user, detail=True)


# 提示旧版创建接口的调用方改用 /api/knowledge
@router.post('/knowledge')
def legacy_create(db: Session = Depends(get_db), user=Depends(security.get_current_user)):
    raise HTTPException(410, '请使用 /api/knowledge 创建知识并指定个人门类')


# 校验知识所有权并提示改用新版编辑接口
@router.put('/knowledge/{knowledge_kid}')
def legacy_update(knowledge_kid: int, db: Session = Depends(get_db), user=Depends(security.get_current_user)):
    spaces.get_item(db, user, knowledge_kid, owner=True)
    raise HTTPException(410, '请使用 /api/knowledge/{kid} 编辑知识')


# 通过旧地址删除当前用户自己的知识条目
@router.delete('/knowledge/{knowledge_kid}')
def legacy_delete(knowledge_kid: int, db: Session = Depends(get_db), user=Depends(security.get_current_user)):
    from app.api.spaces import delete_knowledge
    return delete_knowledge(knowledge_kid, db, user)


# 通过旧地址将知识条目分享为公有知识
@router.patch('/knowledge/{knowledge_id}/publish')
def publish(knowledge_id: int, db: Session = Depends(get_db), user=Depends(security.get_current_user)):
    from app.api.spaces import share
    from app.schemas.spaces import VisibilityInput
    return share(knowledge_id, VisibilityInput(visibility='public'), db, user)


# 提示旧版审核接口的调用方使用新版分享或下架接口
@router.patch('/knowledge/{knowledge_id}/review')
def retired_review(knowledge_id: int, db: Session = Depends(get_db), user=Depends(security.get_current_user)):
    raise HTTPException(410, '新版无需审核；请使用作者分享/撤回，或公有内容下架接口')
