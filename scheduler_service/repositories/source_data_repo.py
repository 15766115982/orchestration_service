from sqlalchemy import select, and_
from sqlalchemy.orm import Session

from scheduler_service.models.tables import SourceData


class SourceDataRepo:
    def __init__(self, session: Session):
        self.session = session

    def create(
        self,
        test_case_id: str,
        user_input: str,
        output: str,
        trace: dict | None = None,
        context: dict | None = None,
        metadata: dict | None = None,
    ) -> SourceData:
        sd = SourceData(
            test_case_id=test_case_id,
            user_input=user_input,
            output=output,
            trace=trace,
            context=context,
            metadata_=metadata,
        )
        self.session.add(sd)
        self.session.commit()
        self.session.refresh(sd)
        return sd

    def get_unevaluated(self, test_case_id: str, limit: int = 100) -> list[SourceData]:
        stmt = (
            select(SourceData)
            .where(
                and_(
                    SourceData.test_case_id == test_case_id,
                    SourceData.is_evaluated == False,  # noqa: E712
                )
            )
            .order_by(SourceData.created_at.asc())
            .limit(limit)
        )
        result = self.session.execute(stmt)
        return list(result.scalars().all())

    def mark_evaluated(self, guid: str) -> None:
        result = self.session.execute(
            select(SourceData).where(SourceData.guid == guid)
        )
        sd = result.scalar_one_or_none()
        if sd:
            sd.is_evaluated = True
            self.session.commit()
