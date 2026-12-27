
import api from "./api";

const conversationService = {
  getConversations: async (page = 1, pageSize = 20, status = "") => {
    const response = await api.get("/conversations/", {
      params: {
        page,
        page_size: pageSize,
        ...(status ? { status } : {}),
      },
    });

    return response.data;
  },

  getConversation: async (conversationId) => {
    const response = await api.get(
      `/conversations/${conversationId}`
    );

    return response.data;
  },

  getMessages: async (conversationId, page = 1, pageSize = 100) => {
    const response = await api.get(
      `/conversations/${conversationId}/messages`,
      {
        params: {
          page,
          page_size: pageSize,
        },
      }
    );

    return response.data;
  },

  sendMessage: async (conversationId, message) => {
    const response = await api.post(
      `/conversations/${conversationId}/messages`,
      { message }
    );

    return response.data;
  },

  sendOperatorMessage: async (conversationId, message) => {
  const response = await api.post(
    `/conversations/${conversationId}/operator-messages`,
    { message }
  );
  return response.data;
},
  takeover: async (conversationId, operatorId = null) => {
    const response = await api.post(
      `/conversations/${conversationId}/takeover`,
      operatorId ? { operator_id: operatorId } : {}
    );

    return response.data;
  },

  resume: async (conversationId) => {
    const response = await api.post(
      `/conversations/${conversationId}/resume`
    );

    return response.data;
  },
};

export default conversationService;
