// 在目标数据库中运行：mongosh mongodb_survey_system schemas/mongo_validators.js
// 只约束基础结构和BSON类型；跳转方向等业务规则由Python负责。

const validators = {
  users: {
    $jsonSchema: {
      bsonType: "object",
      required: ["username", "password_hash", "created_at"],
      properties: {
        username: {bsonType: "string"},
        password_hash: {bsonType: "string"},
        created_at: {bsonType: "date"}
      }
    }
  },
  surveys: {
    $jsonSchema: {
      bsonType: "object",
      required: ["creator_id", "title", "description", "status", "allow_anonymous", "allow_multiple_submissions", "public_id", "questions", "created_at"],
      properties: {
        creator_id: {bsonType: "objectId"}, title: {bsonType: "string"}, description: {bsonType: "string"},
        status: {enum: ["draft", "published", "closed"]},
        allow_anonymous: {bsonType: "bool"}, allow_multiple_submissions: {bsonType: "bool"},
        deadline: {bsonType: ["date", "null"]}, public_id: {bsonType: "string"},
        questions: {
          bsonType: "array",
          items: {
            bsonType: "object", required: ["question_id", "type", "title", "required"],
            properties: {
              question_id: {bsonType: "string"},
              type: {enum: ["single_choice", "multiple_choice", "text", "number"]},
              title: {bsonType: "string"}, required: {bsonType: "bool"},
              options: {bsonType: "array", items: {bsonType: "object", required: ["option_id", "label"], properties: {option_id: {bsonType: "string"}, label: {bsonType: "string"}}}},
              validation: {bsonType: "object"}, jump_rules: {bsonType: "array"}
            }
          }
        },
        created_at: {bsonType: "date"}, published_at: {bsonType: ["date", "null"]}, closed_at: {bsonType: ["date", "null"]}
      }
    }
  },
  responses: {
    $jsonSchema: {
      bsonType: "object", required: ["survey_id", "respondent_id", "answers", "submitted_at"],
      properties: {
        survey_id: {bsonType: "objectId"}, respondent_id: {bsonType: "objectId"},
        answers: {bsonType: "array", items: {bsonType: "object", required: ["question_id", "value"], properties: {question_id: {bsonType: "string"}, value: {bsonType: ["string", "array", "int", "long", "double", "decimal"]}}}},
        submitted_at: {bsonType: "date"}
      }
    }
  }
};

for (const [name, validator] of Object.entries(validators)) {
  if (!db.getCollectionNames().includes(name)) db.createCollection(name, {validator});
  else db.runCommand({collMod: name, validator});
}

db.users.createIndex({username: 1}, {unique: true, name: "username_unique"});
db.surveys.createIndex({public_id: 1}, {unique: true, name: "public_id_unique"});
db.surveys.createIndex({creator_id: 1}, {name: "creator_id"});
db.responses.createIndex({survey_id: 1}, {name: "survey_id"});
db.responses.createIndex({survey_id: 1, respondent_id: 1}, {name: "survey_respondent"});
print("MongoDB collections、validators和indexes初始化完成");

