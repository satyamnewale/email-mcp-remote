
from database.attachment_repository import AttachmentRepository


class AttachmentStorage:
    """
    Storage abstraction for attachment metadata.

    This layer delegates persistence operations to the
    PostgreSQL repository.
    """

    def __init__(self, repository: AttachmentRepository):
        self.repository = repository

    async def create(self, **attachment_data):
        return await self.repository.create(**attachment_data)

    async def get_by_id(self, attachment_id, user_id):
        return await self.repository.get_by_id(
            attachment_id=attachment_id,
            user_id=user_id,
        )

    async def list_by_message(self, message_id, user_id):
        return await self.repository.list_by_message(
            message_id=message_id,
            user_id=user_id,
        )

    async def update_status(self, attachment_id, user_id, status):
        return await self.repository.update_status(
            attachment_id=attachment_id,
            user_id=user_id,
            status=status,
        )

    async def delete(self, attachment_id, user_id):
        return await self.repository.delete(
            attachment_id=attachment_id,
            user_id=user_id,
        )
