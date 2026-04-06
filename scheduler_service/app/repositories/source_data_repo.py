from __future__ import annotations

from sqlalchemy import select, and_, update
from sqlalchemy.orm import Session

from app.models.tables import SourceData
from app.repositories.base import BaseRepository


class SourceDataRepo(BaseRepository):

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
                    SourceData.is_evaluated.is_(False),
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

    def mark_evaluated_batch(self, guids: list[str]) -> int:
        """Mark multiple source data entries as evaluated in a single query.

        Args:
            guids: List of source data GUIDs to mark as evaluated

        Returns:
            Number of rows updated
        """
        if not guids:
            return 0

        stmt = (
            update(SourceData)
            .where(SourceData.guid.in_(guids))
            .values(is_evaluated=True)
        )
        result = self.session.execute(stmt)
        self.session.commit()
        return result.rowcount
